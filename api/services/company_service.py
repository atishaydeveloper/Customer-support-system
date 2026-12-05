from psycopg.rows import dict_row

def get_all_companies(pool) -> list[dict]:
    with pool.connection() as conn:
        res = conn.execute("""
            SELECT id, name, domain, support_email, tagline, greeting, index, created_at, updated_at
            FROM public.companies
            ORDER BY name ASC;
        """)
        return list(res.fetchall() or [])

def get_company(pool, company_id: str) -> dict | None:
    if not pool or not hasattr(pool, "connection"):
        return None
    with pool.connection() as conn:
        res = conn.execute("""
            SELECT id, name, domain, support_email, tagline, greeting, index, created_at, updated_at
            FROM public.companies
            WHERE id = %s;
        """, (company_id,))
        row = res.fetchone() if res else None
        return row if isinstance(row, dict) else None

def update_company(pool, company_id: str, patch: dict) -> dict | None:
    allowed = ["name", "domain", "support_email", "tagline", "greeting", "index"]
    fields = []
    values = []
    for k in allowed:
        if k in patch and patch[k] is not None:
            fields.append(f"{k} = %s")
            values.append(patch[k])
    
    if not fields:
        return get_company(pool, company_id)
    
    values.append(company_id)
    sql = f"""
        UPDATE public.companies
        SET {', '.join(fields)}, updated_at = now()
        WHERE id = %s
        RETURNING id, name, domain, support_email, tagline, greeting, index, created_at, updated_at;
    """
    with pool.connection() as conn:
        res = conn.execute(sql, tuple(values))
        return res.fetchone() if res else None

def create_company(pool, data: dict) -> dict:
    with pool.connection() as conn:
        res = conn.execute("""
            INSERT INTO public.companies (id, name, domain, support_email, tagline, greeting, index)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id, name, domain, support_email, tagline, greeting, index, created_at, updated_at;
        """, (
            data["id"],
            data["name"],
            data.get("domain", f"{data['id']}.com"),
            data.get("support_email", f"support@{data['id']}.com"),
            data.get("tagline", ""),
            data.get("greeting", f"Hi! How can we help you today?"),
            data.get("index", "crackers-customer-support-v2"),
        ))
        return res.fetchone()
