import logging
from dataclasses import asdict, is_dataclass
from enum import Enum
from typing import Any
from psycopg.types.json import Jsonb

logger = logging.getLogger(__name__)


def _serialize_json_value(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return _serialize_json_value(asdict(value))
    if isinstance(value, dict):
        return {str(k): _serialize_json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialize_json_value(v) for v in value]
    return value


def _extract_evidence_records(evidence_sheet: Any) -> list[dict[str, Any]]:
    """
    Extract serializable evidence chunk summaries from an EvidenceSheet dataclass or dict.
    """
    if not evidence_sheet:
        return []

    if is_dataclass(evidence_sheet):
        sheet_dict = _serialize_json_value(asdict(evidence_sheet))
    elif isinstance(evidence_sheet, dict):
        sheet_dict = _serialize_json_value(evidence_sheet)
    else:
        return []

    chunks = sheet_dict.get("evidence") or []
    records = []
    for c in chunks:
        if not isinstance(c, dict):
            continue
        pages = c.get("page_numbers") or []
        pages_str = (
            "-".join(str(p) for p in pages)
            if isinstance(pages, list) and len(pages) > 1
            else (str(pages[0]) if isinstance(pages, list) and pages else str(pages or ""))
        )
        rel_raw = str(c.get("relevance") or "partial")
        if rel_raw == "relevant":
            rel_ui = "high"
        elif rel_raw == "partially_relevant":
            rel_ui = "partial"
        else:
            rel_ui = "low"

        records.append({
            "chunk_id": c.get("chunk_id"),
            "document_id": c.get("document_id"),
            "doc": c.get("document_title") or "Document",
            "section": c.get("section_path") or "General",
            "pages": pages_str or "1",
            "relevance": rel_ui,
            "applicability": c.get("applicability"),
            "validation_status": c.get("validation_status"),
        })
    return records


def save_request_diagnostics(
    pool,
    *,
    conversation_id: str,
    request_id: str,
    company_id: str,
    state: dict[str, Any],
) -> None:
    """
    Persist structured LangGraph diagnostics (severity, gaps, collected facts,
    reasoning, search query, evidence) outside opaque checkpoint blobs.
    """
    if not pool or not hasattr(pool, "connection") or not isinstance(state, dict):
        return

    intent = state.get("intent")
    severity = state.get("severity")
    if not isinstance(severity, int):
        severity = None
    action = state.get("action")
    resolution_status = state.get("resolution_status")
    customer_satisfaction = state.get("customer_satisfaction")
    escalation = state.get("escalation")
    if not isinstance(escalation, bool):
        escalation = bool(state.get("status") == "escalated")
    customer_effort = state.get("customer_effort")
    reasoning = state.get("reasoning")
    search_query = state.get("search_query")
    collected = _serialize_json_value(state.get("collected_information") or {})
    if not isinstance(collected, dict):
        collected = {}
    unavailable = _serialize_json_value(state.get("unavailable_information") or [])
    if not isinstance(unavailable, list):
        unavailable = []
    gaps = _serialize_json_value(state.get("gaps") or [])
    if not isinstance(gaps, list):
        gaps = []
    evidence = _extract_evidence_records(state.get("evidence_sheet"))

    with pool.connection() as conn:
        conn.execute(
            """
            INSERT INTO public.request_diagnostics (
                request_id,
                conversation_id,
                company_id,
                intent,
                severity,
                action,
                resolution_status,
                customer_satisfaction,
                escalation,
                customer_effort,
                reasoning,
                search_query,
                collected_information,
                unavailable_information,
                gaps,
                evidence,
                updated_at
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW()
            )
            ON CONFLICT (request_id) DO UPDATE SET
                intent = COALESCE(EXCLUDED.intent, public.request_diagnostics.intent),
                severity = COALESCE(EXCLUDED.severity, public.request_diagnostics.severity),
                action = COALESCE(EXCLUDED.action, public.request_diagnostics.action),
                resolution_status = COALESCE(EXCLUDED.resolution_status, public.request_diagnostics.resolution_status),
                customer_satisfaction = COALESCE(EXCLUDED.customer_satisfaction, public.request_diagnostics.customer_satisfaction),
                escalation = EXCLUDED.escalation,
                customer_effort = COALESCE(EXCLUDED.customer_effort, public.request_diagnostics.customer_effort),
                reasoning = COALESCE(EXCLUDED.reasoning, public.request_diagnostics.reasoning),
                search_query = COALESCE(EXCLUDED.search_query, public.request_diagnostics.search_query),
                collected_information = EXCLUDED.collected_information,
                unavailable_information = EXCLUDED.unavailable_information,
                gaps = EXCLUDED.gaps,
                evidence = CASE
                    WHEN jsonb_array_length(EXCLUDED.evidence) > 0 THEN EXCLUDED.evidence
                    ELSE public.request_diagnostics.evidence
                END,
                updated_at = NOW();
            """,
            (
                str(request_id),
                str(conversation_id),
                company_id or "crackers",
                intent,
                severity,
                action,
                resolution_status,
                customer_satisfaction,
                escalation,
                customer_effort,
                reasoning,
                search_query,
                Jsonb(collected),
                Jsonb(unavailable),
                Jsonb(gaps),
                Jsonb(evidence),
            ),
        )


def get_diagnostics_for_conversations(
    pool,
    conversation_ids: list[str],
) -> dict[str, dict[str, Any]]:
    """
    Fetch the latest structured diagnostics row per conversation_id.
    """
    if not pool or not conversation_ids:
        return {}

    str_ids = [str(cid) for cid in conversation_ids]
    try:
        with pool.connection() as conn:
            res = conn.execute(
                """
                SELECT DISTINCT ON (conversation_id)
                    conversation_id,
                    request_id,
                    intent,
                    severity,
                    action,
                    resolution_status,
                    customer_satisfaction,
                    escalation,
                    customer_effort,
                    reasoning,
                    search_query,
                    collected_information,
                    unavailable_information,
                    gaps,
                    evidence,
                    updated_at
                FROM public.request_diagnostics
                WHERE conversation_id = ANY(%s)
                ORDER BY conversation_id, updated_at DESC;
                """,
                (str_ids,),
            )
            rows = res.fetchall() or []
    except Exception as exc:
        logger.debug("Unable to fetch request_diagnostics (falling back to defaults): %s", exc)
        return {}

    by_conv: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        cid = str(row["conversation_id"])
        by_conv[cid] = row
    return by_conv
