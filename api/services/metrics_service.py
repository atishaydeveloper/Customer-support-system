import datetime
import logging
from psycopg.rows import dict_row

logger = logging.getLogger(__name__)

try:
    from customer_support.api.services.storage_service import create_image_signed_url
except ImportError:
    def create_image_signed_url(path: str) -> str:
        return path

try:
    from customer_support.api.services.diagnostics_service import get_diagnostics_for_conversations
except ImportError:
    def get_diagnostics_for_conversations(pool, conversation_ids: list[str]) -> dict:
        return {}


def _map_severity_label(severity_val: int | str | None, *, escalated: bool = False) -> str:
    if isinstance(severity_val, int):
        if severity_val >= 5:
            return "critical"
        if severity_val == 4:
            return "high"
        if severity_val == 3:
            return "medium"
        return "low"
    if isinstance(severity_val, str) and severity_val in ("low", "medium", "high", "critical"):
        return severity_val
    return "high" if escalated else "medium"

def get_company_metrics(pool, company_id: str) -> dict:
    with pool.connection() as conn:
        # 1. Total conversations (7d and all time)
        res_stats = conn.execute("""
            SELECT 
                count(*) as total_all,
                count(*) FILTER (WHERE created_at >= now() - interval '7 days') as total_7d,
                count(*) FILTER (WHERE status = 'completed') as resolved,
                count(*) FILTER (WHERE status = 'escalated') as escalated
            FROM public.conversation_ownership
            WHERE company_id = %s;
        """, (company_id,))
        stats = res_stats.fetchone() or {"total_all": 0, "total_7d": 0, "resolved": 0, "escalated": 0}

        total_all = stats["total_all"]
        total_7d = stats["total_7d"]
        resolved = stats["resolved"]
        escalated = stats["escalated"]

        # Active documents count
        res_doc = conn.execute("""
            SELECT count(*) as doc_count
            FROM public.company_documents
            WHERE company_id = %s AND active = true;
        """, (company_id,))
        doc_row = res_doc.fetchone()
        active_docs = doc_row["doc_count"] if doc_row else 0

        # Company search index
        res_comp = conn.execute("SELECT index FROM public.companies WHERE id = %s;", (company_id,))
        comp_row = res_comp.fetchone()
        index_name = comp_row["index"] if comp_row else "crackers-customer-support-v2"

        # 2. Weekly volume breakdown for the last 7 days in a single batch query
        now = datetime.datetime.now(datetime.timezone.utc)
        seven_days_ago = (now - datetime.timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)
        res_days = conn.execute("""
            SELECT 
                date_trunc('day', created_at) as day_dt,
                count(*) as conv_count,
                count(*) FILTER (WHERE status = 'escalated') as esc_count
            FROM public.conversation_ownership
            WHERE company_id = %s AND created_at >= %s
            GROUP BY date_trunc('day', created_at)
            ORDER BY day_dt ASC;
        """, (company_id, seven_days_ago))
        rows_by_day = {}
        for r in (res_days.fetchall() or []):
            dt = r.get("day_dt") or now
            key = dt.date() if hasattr(dt, "date") else dt
            rows_by_day[key] = r

        days_data = []
        for i in range(6, -1, -1):
            cur_date = (now - datetime.timedelta(days=i)).date()
            matched = rows_by_day.get(cur_date) or {}
            day_label = (now - datetime.timedelta(days=i)).strftime("%a")
            days_data.append({
                "day": day_label,
                "conversations": matched.get("conv_count", 0),
                "escalated": matched.get("esc_count", 0),
            })

        # 3. Needs your team (recent escalated conversations)
        res_esc = conn.execute("""
            SELECT 
                co.conversation_id as id,
                co.status,
                co.customer_name,
                co.created_at,
                co.updated_at,
                (
                    SELECT cm.content
                    FROM public.conversation_messages cm
                    WHERE cm.conversation_id = co.conversation_id AND cm.role = 'user'
                    ORDER BY cm.sequence_number ASC
                    LIMIT 1
                ) as first_user_query,
                co.last_message_preview
            FROM public.conversation_ownership co
            WHERE co.company_id = %s AND co.status = 'escalated'
            ORDER BY co.updated_at DESC
            LIMIT 10;
        """, (company_id,))
        escalated_rows = res_esc.fetchall() or []

        esc_ids = [str(r["id"]) for r in escalated_rows if r.get("id")]
        esc_diag = get_diagnostics_for_conversations(pool, esc_ids) if esc_ids else {}

        needs_team = []
        for r in escalated_rows:
            cid = str(r["id"])
            diag = esc_diag.get(cid) or {}
            query = r.get("first_user_query") or r.get("subject") or r.get("last_message_preview") or "Escalated case"
            first_line = query.split("\n")[0].strip()
            needs_team.append({
                "id": cid,
                "subject": first_line[:140],
                "customer": r.get("customer_name") or "Customer",
                "updated": _relative_time(r["updated_at"]),
                "severity": _map_severity_label(diag.get("severity"), escalated=True),
            })

        # Calculate rates
        resolution_rate = f"{round((resolved / total_all) * 100)}%" if total_all > 0 else "100%"
        escalation_rate = f"{round((escalated / total_all) * 100, 1)}%" if total_all > 0 else "0.0%"

        return {
            "stats": [
                {"k": "Conversations (7d)", "v": f"{total_7d:,}", "d": f"{total_all:,} all time"},
                {"k": "Resolved by assistant", "v": resolution_rate, "d": f"{resolved} conversations"},
                {"k": "Escalated to team", "v": str(escalated), "d": f"{escalation_rate} of total"},
                {"k": "Active documents", "v": str(active_docs), "d": index_name},
            ],
            "weeklyVolume": days_data,
            "needsTeam": needs_team,
        }

def get_company_conversations(pool, company_id: str, limit: int = 50, offset: int = 0) -> list[dict]:
    with pool.connection() as conn:
        res = conn.execute("""
            SELECT 
                co.conversation_id as id,
                co.status,
                co.customer_name,
                co.customer_email,
                co.last_message_preview,
                co.created_at,
                co.updated_at
            FROM public.conversation_ownership co
            WHERE co.company_id = %s
            ORDER BY co.updated_at DESC
            LIMIT %s OFFSET %s;
        """, (company_id, limit, offset))
        rows = res.fetchall() or []
        if not rows:
            return []

        conv_ids = [r["id"] for r in rows]
        diag_by_conv = get_diagnostics_for_conversations(pool, [str(cid) for cid in conv_ids])

        # Fetch messages for all conversations in a single batch
        res_msgs = conn.execute("""
            SELECT conversation_id, role, content as text, storage_path
            FROM public.conversation_messages
            WHERE conversation_id = ANY(%s)
            ORDER BY sequence_number ASC;
        """, (conv_ids,))
        all_msgs = res_msgs.fetchall() or []
        msgs_by_conv: dict[str, list[dict]] = {}
        for m in all_msgs:
            cid = str(m["conversation_id"])
            if cid not in msgs_by_conv:
                msgs_by_conv[cid] = []

            image_url = None
            storage_path = m.get("storage_path")
            if storage_path:
                try:
                    image_url = create_image_signed_url(storage_path)
                except Exception as exc:
                    logger.debug("Failed to create signed URL for %s: %s", storage_path, exc)

            msgs_by_conv[cid].append({
                "role": "customer" if m["role"] == "user" else "assistant",
                "text": m["text"] or "",
                "image": image_url,
                "imageUrl": image_url,
            })

        # Fetch latest intent for each conversation in a single batch
        res_req = conn.execute("""
            SELECT DISTINCT ON (conversation_id) conversation_id, intent
            FROM public.conversation_requests
            WHERE conversation_id = ANY(%s)
            ORDER BY conversation_id, created_at DESC;
        """, (conv_ids,))
        req_rows = res_req.fetchall() or []
        intent_by_conv = {
            str(rq["conversation_id"]): rq["intent"]
            for rq in req_rows if rq.get("intent")
        }

        conversations = []
        for r in rows:
            cid = str(r["id"])
            msgs = msgs_by_conv.get(cid, [])
            diag = diag_by_conv.get(cid) or {}
            intent = diag.get("intent") or intent_by_conv.get(cid, "General Inquiry")

            is_escalated = (r["status"] == "escalated") or bool(diag.get("escalation"))
            is_resolved = (r["status"] == "completed") or (diag.get("resolution_status") == "resolved")

            # The heading of each conversation MUST be the user's query, NOT the assistant's reply
            customer_queries = [
                m["text"].strip() for m in msgs
                if m["role"] == "customer" and m.get("text") and m["text"].strip()
            ]
            if customer_queries:
                first_query = customer_queries[0]
                first_line = first_query.split("\n")[0].strip()
                subject = first_line[:140] if len(first_line) > 140 else first_line
            elif msgs and msgs[0].get("text"):
                first_line = msgs[0]["text"].split("\n")[0].strip()
                subject = first_line[:140] if len(first_line) > 140 else first_line
            else:
                subject = "New inquiry"

            collected_raw = diag.get("collected_information")
            if isinstance(collected_raw, dict):
                collected_list = [f"{k}: {v}" for k, v in collected_raw.items()]
            elif isinstance(collected_raw, list):
                collected_list = [str(item) for item in collected_raw]
            else:
                collected_list = []

            gaps_raw = diag.get("gaps")
            gaps_list = [str(g) for g in gaps_raw] if isinstance(gaps_raw, list) else []

            sat_raw = diag.get("customer_satisfaction")
            if sat_raw == "satisfied":
                satisfaction = "satisfied"
            elif sat_raw == "dissatisfied":
                satisfaction = "frustrated"
            elif sat_raw == "unclear":
                satisfaction = "neutral"
            else:
                satisfaction = "frustrated" if is_escalated else "satisfied"

            action_val = diag.get("action") or ("escalate" if is_escalated else "proceed")
            evidence_raw = diag.get("evidence")
            evidence_list = evidence_raw if isinstance(evidence_raw, list) else []

            conversations.append({
                "id": cid,
                "customer": r.get("customer_name") or "Customer",
                "email": r.get("customer_email") or "customer@example.com",
                "subject": subject,
                "intent": intent,
                "severity": _map_severity_label(diag.get("severity"), escalated=is_escalated),
                "action": action_val,
                "resolution": "resolved" if is_resolved else "unresolved",
                "satisfaction": satisfaction,
                "escalated": is_escalated,
                "updated": _relative_time(r["updated_at"]),
                "messages": msgs,
                "collected": collected_list,
                "gaps": gaps_list,
                "reasoning": diag.get("reasoning") or "Processed via Relay multi-request agent workflow.",
                **({"searchQuery": diag["search_query"]} if diag.get("search_query") else {}),
                **({"evidence": evidence_list} if evidence_list else {}),
            })

        return conversations

def _relative_time(dt: datetime.datetime | None) -> str:
    if not dt:
        return "recently"
    now = datetime.datetime.now(datetime.timezone.utc)
    diff = now - dt
    seconds = int(diff.total_seconds())
    if seconds < 60:
        return "just now"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} min ago"
    hours = minutes // 60
    if hours < 24:
        return f"{hours} hr ago"
    days = hours // 24
    return f"{days} d ago"
