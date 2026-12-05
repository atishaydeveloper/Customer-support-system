from psycopg.rows import dict_row

PROMPT_CATALOG_META = [
    ("intent", "Intent Classifier", "Classifies the request into Billing, Technical Support, or General Inquiry."),
    ("image", "Image Analyser", "Extracts visible error codes, UI states, and diagnostic clues from screenshots."),
    ("reasoner", "Reasoner", "Owns severity, information gaps, resolution status, and escalation decisions."),
    ("followup", "Follow-up Agent", "Chooses ask_followup, proceed, escalate, or exit."),
    ("query", "Retrieval Query Generator", "Writes a PII-free knowledge-base search query."),
    ("curator", "Solution Curator", "Evaluates retrieved chunks for relevance, applicability, and policy gaps."),
    ("builder", "Solution Builder", "Writes the grounded customer-facing response."),
    ("handlers", "Billing & Tech Handlers", "Prepares structured internal escalation emails and dispatches them."),
]


def get_backend_base_prompts(company: dict | None = None) -> dict[str, str]:
    """
    Return the actual core backend agent prompts from workflow.py, llm.py, and prompts/*.txt
    rendered with the active company's name (or {{company_name}} when no company is passed).
    """
    from customer_support.llm import IMAGE_ANALYSER_BASE_PROMPT
    from customer_support.utils import load_prompt
    from customer_support.workflow import (
        build_billing_handler_base_prompt,
        build_intent_classifier_base_prompt,
        build_retrieval_query_base_prompt,
        build_solution_curator_base_prompt,
        build_technical_support_handler_base_prompt,
    )

    comp = company if isinstance(company, dict) else {}
    company_name = comp.get("name") or "{{company_name}}"

    billing_base = build_billing_handler_base_prompt(
        company_name=company_name,
        context_json="<escalation_context_json>",
    )
    tech_base = build_technical_support_handler_base_prompt(
        company_name=company_name,
        context_json="<escalation_context_json>",
    )

    return {
        "intent": build_intent_classifier_base_prompt(
            company_name=company_name,
            query="<customer_query>",
        ),
        "image": IMAGE_ANALYSER_BASE_PROMPT,
        "reasoner": load_prompt(
            "reasoner_prompt",
            name="<customer_name>",
            intent="<classified_intent>",
            context="<conversation_context>",
            collected_information="<collected_information>",
            unavailable_information="<unavailable_information>",
            asked_questions="<asked_questions>",
            customer_effort="<customer_effort>",
        ).strip(),
        "followup": load_prompt(
            "followup_prompt",
            context="<conversation_context>",
            severity="<severity_1_to_5>",
            gaps="<identified_gaps>",
            collected_information="<collected_information>",
            unavailable_information="<unavailable_information>",
            asked_questions="<asked_questions>",
            customer_effort="<customer_effort>",
            customer_satisfaction="<customer_satisfaction>",
            resolution_status="<resolution_status>",
            escalation="<escalation_bool>",
        ).strip(),
        "query": build_retrieval_query_base_prompt(
            company_name=company_name,
            input_json="<generator_input_json>",
        ),
        "curator": build_solution_curator_base_prompt(
            company_name=company_name,
            input_json="<curator_input_json>",
        ),
        "builder": load_prompt(
            "solution_builder_prompt",
            company_name=company_name,
            query="<customer_query>",
            conversation_history="<conversation_history>",
            evidence_sheet="<assessed_evidence_sheet>",
        ).strip(),
        "handlers": (
            "=== Billing Escalation Handler ===\n"
            f"{billing_base}\n\n"
            "=== Technical Support Escalation Handler ===\n"
            f"{tech_base}"
        ),
    }


def _attach_base_prompt(row: dict, base_prompts: dict[str, str]) -> dict:
    key = row.get("id") or row.get("prompt_key")
    enriched = dict(row)
    if isinstance(key, str) and key in base_prompts:
        enriched["base_prompt"] = base_prompts[key]
    return enriched


def get_company_prompts(
    pool,
    company_id: str,
    company_info: dict | None = None,
) -> list[dict]:
    with pool.connection() as conn:
        res = conn.execute("""
            SELECT prompt_key as id, name, role, template, updated_at
            FROM public.company_prompts
            WHERE company_id = %s
            ORDER BY prompt_key ASC;
        """, (company_id,))
        rows = list(res.fetchall() or [])

    base_prompts = get_backend_base_prompts(company_info)
    if not rows:
        return [
            {
                "id": key,
                "name": name,
                "role": role,
                "template": "",
                "base_prompt": base_prompts.get(key, ""),
            }
            for key, name, role in PROMPT_CATALOG_META
        ]

    return [_attach_base_prompt(r, base_prompts) if isinstance(r, dict) else r for r in rows]


def get_company_prompt(pool, company_id: str, prompt_key: str) -> dict | None:
    with pool.connection() as conn:
        res = conn.execute("""
            SELECT prompt_key as id, name, role, template, updated_at
            FROM public.company_prompts
            WHERE company_id = %s AND prompt_key = %s;
        """, (company_id, prompt_key))
        return res.fetchone() if res else None


def update_company_prompt(
    pool,
    company_id: str,
    prompt_key: str,
    template: str,
    company_info: dict | None = None,
) -> dict | None:
    meta = next(((name, role) for key, name, role in PROMPT_CATALOG_META if key == prompt_key), None)
    default_name = meta[0] if meta else prompt_key.title()
    default_role = meta[1] if meta else "Agent prompt override."

    with pool.connection() as conn:
        res = conn.execute("""
            INSERT INTO public.company_prompts (company_id, prompt_key, name, role, template, updated_at)
            VALUES (%s, %s, %s, %s, %s, now())
            ON CONFLICT (company_id, prompt_key) DO UPDATE SET
                template = EXCLUDED.template,
                updated_at = now()
            RETURNING prompt_key as id, name, role, template, updated_at;
        """, (company_id, prompt_key, default_name, default_role, template))
        row = res.fetchone() if res else None
        if isinstance(row, dict):
            base_prompts = get_backend_base_prompts(company_info)
            return _attach_base_prompt(row, base_prompts)
        return row

def seed_default_prompts_for_company(pool, company_id: str):
    with pool.connection() as conn:
        conn.execute("""
            INSERT INTO public.company_prompts (company_id, prompt_key, name, role, template)
            SELECT %s, prompt_key, name, role, template
            FROM public.company_prompts
            WHERE company_id = 'crackers'
            ON CONFLICT (company_id, prompt_key) DO NOTHING;
        """, (company_id,))

def render_prompt_template(template: str, company: dict) -> str:
    name = company.get("name", "Support")
    domain = company.get("domain", "support.com")
    email = company.get("support_email", "support@example.com")
    return (
        template
        .replace("{{company_name}}", name)
        .replace("{{company_domain}}", domain)
        .replace("{{support_email}}", email)
    )


def get_rendered_company_prompts(
    pool,
    company_id: str,
    company_info: dict | None = None,
) -> dict[str, str]:
    """
    Fetch all prompt templates for a company from PostgreSQL and render
    {{company_name}}, {{company_domain}}, and {{support_email}} placeholders.
    Returns a dict keyed by prompt_key (e.g. 'intent', 'image', 'reasoner', ...).
    """
    if not pool or not hasattr(pool, "connection") or not company_id:
        return {}

    try:
        rows = get_company_prompts(pool, company_id)
    except Exception:
        return {}

    company_ctx = company_info if isinstance(company_info, dict) else {
        "id": company_id,
        "name": company_id.title() if company_id != "crackers" else "Crackers",
        "domain": f"{company_id}.shop",
        "support_email": f"support@{company_id}.shop",
    }

    rendered: dict[str, str] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        key = row.get("id") or row.get("prompt_key")
        tpl = row.get("template")
        if isinstance(key, str) and isinstance(tpl, str) and tpl.strip():
            rendered[key] = render_prompt_template(tpl, company_ctx)
    return rendered
