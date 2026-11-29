from psycopg.rows import dict_row

def get_company_documents(pool, company_id: str) -> list[dict]:
    with pool.connection() as conn:
        res = conn.execute("""
            SELECT 
                id, 
                title, 
                file_name as "fileName", 
                version, 
                effective_date::text as "effectiveDate", 
                pages, 
                chunks, 
                status, 
                active, 
                category,
                error_message as "errorMessage",
                created_at as "createdAt"
            FROM public.company_documents
            WHERE company_id = %s
            ORDER BY created_at DESC;
        """, (company_id,))
        return list(res.fetchall() or [])

def create_document_record(pool, data: dict) -> dict:
    with pool.connection() as conn:
        res = conn.execute("""
            INSERT INTO public.company_documents (
                id, company_id, title, file_name, version, pages, chunks, status, active, category, storage_path
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING 
                id, title, file_name as "fileName", version, effective_date::text as "effectiveDate",
                pages, chunks, status, active, category, created_at as "createdAt";
        """, (
            data["id"],
            data["company_id"],
            data["title"],
            data["file_name"],
            data.get("version", "1.0"),
            data.get("pages", 0),
            data.get("chunks", 0),
            data.get("status", "processing"),
            data.get("active", True),
            data.get("category", "General"),
            data.get("storage_path"),
        ))
        return res.fetchone() if res else {}

def update_document_status(
    pool,
    document_id: str,
    status: str,
    pages: int | None = None,
    chunks: int | None = None,
    error_message: str | None = None
) -> None:
    fields = ["status = %s", "updated_at = now()"]
    values = [status]
    if pages is not None:
        fields.append("pages = %s")
        values.append(pages)
    if chunks is not None:
        fields.append("chunks = %s")
        values.append(chunks)
    if error_message is not None:
        fields.append("error_message = %s")
        values.append(error_message)
    values.append(document_id)

    sql = f"""
        UPDATE public.company_documents
        SET {', '.join(fields)}
        WHERE id = %s;
    """
    with pool.connection() as conn:
        conn.execute(sql, tuple(values))

def toggle_document_active(pool, company_id: str, document_id: str, active: bool) -> dict | None:
    with pool.connection() as conn:
        res = conn.execute("""
            UPDATE public.company_documents
            SET active = %s, updated_at = now()
            WHERE id = %s AND company_id = %s
            RETURNING id, active, status;
        """, (active, document_id, company_id))
        return res.fetchone() if res else None
