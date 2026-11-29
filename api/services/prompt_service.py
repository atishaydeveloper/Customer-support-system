from psycopg.rows import dict_row

def get_company_prompts(pool, company_id: str) -> list[dict]:
    with pool.connection() as conn:
        res = conn.execute("""
            SELECT prompt_key as id, name, role, template, updated_at
            FROM public.company_prompts
            WHERE company_id = %s
            ORDER BY prompt_key ASC;
        """, (company_id,))
        return list(res.fetchall() or [])

def get_company_prompt(pool, company_id: str, prompt_key: str) -> dict | None:
    with pool.connection() as conn:
        res = conn.execute("""
            SELECT prompt_key as id, name, role, template, updated_at
            FROM public.company_prompts
            WHERE company_id = %s AND prompt_key = %s;
        """, (company_id, prompt_key))
        return res.fetchone() if res else None

def update_company_prompt(pool, company_id: str, prompt_key: str, template: str) -> dict | None:
    with pool.connection() as conn:
        res = conn.execute("""
            UPDATE public.company_prompts
            SET template = %s, updated_at = now()
            WHERE company_id = %s AND prompt_key = %s
            RETURNING prompt_key as id, name, role, template, updated_at;
        """, (template, company_id, prompt_key))
        return res.fetchone() if res else None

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
