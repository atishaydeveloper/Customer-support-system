from psycopg.types.json import Jsonb


def create_request(
    pool,
    conversation_id: str,
    original_query: dict,
    idempotency_key: str | None = None,
    company_id: str = "crackers",
) -> str:
    """
    Create a new independent customer request.
    Returns its request_id.
    """

    payload = dict(original_query)
    if idempotency_key:
        payload["idempotency_key"] = idempotency_key

    with pool.connection() as connection:
        result = connection.execute(
            """
            INSERT INTO public.conversation_requests (
                conversation_id,
                company_id,
                original_query,
                status
            )
            VALUES (%s, %s, %s, %s)
            RETURNING request_id
            """,
            (
                conversation_id,
                company_id,
                Jsonb(payload),
                "processing",
            ),
        ).fetchone()

    return str(result["request_id"])


def update_request(
    pool,
    request_id: str,
    *,
    status: str | None = None,
    intent: str | None = None,
) -> None:
    """
    Update request lifecycle status and/or classified intent.
    """

    updates = []
    params = []

    if status is not None:
        updates.append("status = %s")
        params.append(status)

    if intent is not None:
        updates.append("intent = %s")
        params.append(intent)

    if not updates:
        return

    updates.append("updated_at = NOW()")
    params.append(request_id)

    query = f"""
        UPDATE public.conversation_requests
        SET {", ".join(updates)}
        WHERE request_id = %s
    """

    with pool.connection() as connection:
        connection.execute(query, params)


def get_request(
    pool,
    request_id: str,
) -> dict | None:
    """
    Retrieve an individual request.
    """

    with pool.connection() as connection:
        result = connection.execute(
            """
            SELECT *
            FROM public.conversation_requests
            WHERE request_id = %s
            """,
            (request_id,),
        ).fetchone()

    return result


def get_conversation_requests(
    pool,
    conversation_id: str,
) -> list[dict]:
    """
    Retrieve all requests belonging to a conversation.
    """

    with pool.connection() as connection:
        results = connection.execute(
            """
            SELECT
                request_id,
                conversation_id,
                original_query,
                intent,
                status,
                created_at,
                updated_at
            FROM public.conversation_requests
            WHERE conversation_id = %s
            ORDER BY created_at ASC
            """,
            (conversation_id,),
        ).fetchall()

    return results


def get_pending_requests(
    pool,
    conversation_id: str,
) -> list[dict]:
    """
    Retrieve requests that are waiting for customer input.
    """

    with pool.connection() as connection:
        results = connection.execute(
            """
            SELECT
                request_id,
                original_query,
                intent,
                status,
                created_at,
                updated_at
            FROM public.conversation_requests
            WHERE conversation_id = %s
              AND status = 'awaiting_input'
            ORDER BY updated_at DESC
            """,
            (conversation_id,),
        ).fetchall()

    return results


def get_processing_requests(
    pool,
    conversation_id: str,
) -> list[dict]:
    """
    Retrieve requests that are currently in 'processing' status.
    """

    with pool.connection() as connection:
        results = connection.execute(
            """
            SELECT
                request_id,
                original_query,
                intent,
                status,
                created_at,
                updated_at
            FROM public.conversation_requests
            WHERE conversation_id = %s
              AND status = 'processing'
            ORDER BY created_at DESC
            """,
            (conversation_id,),
        ).fetchall()

    return results


def get_request_by_idempotency_key(
    pool,
    conversation_id: str,
    idempotency_key: str,
) -> dict | None:
    """
    Check if a request with the given idempotency_key already exists for this conversation.
    """

    with pool.connection() as connection:
        result = connection.execute(
            """
            SELECT
                request_id,
                conversation_id,
                original_query,
                intent,
                status,
                created_at,
                updated_at
            FROM public.conversation_requests
            WHERE conversation_id = %s
              AND original_query->>'idempotency_key' = %s
            ORDER BY created_at DESC
            LIMIT 1
            """,
            (conversation_id, idempotency_key),
        ).fetchone()

    return result


def reap_stale_processing_requests(
    pool,
    conversation_id: str | None = None,
    stale_timeout_seconds: int = 300,
) -> int:
    """
    Mark requests stuck in 'processing' longer than stale_timeout_seconds as 'failed'.
    Also updates the parent conversation status if left in 'processing'.
    Returns the count of reaped requests.
    """

    query = """
        UPDATE public.conversation_requests
        SET status = 'failed', updated_at = NOW()
        WHERE status = 'processing'
          AND updated_at < NOW() - (%s || ' seconds')::interval
    """
    params: list = [stale_timeout_seconds]

    if conversation_id:
        query += " AND conversation_id = %s"
        params.append(conversation_id)

    query += " RETURNING request_id, conversation_id"

    with pool.connection() as connection:
        reaped = connection.execute(query, tuple(params)).fetchall()
        if reaped:
            conv_ids = list({row["conversation_id"] for row in reaped})
            for c_id in conv_ids:
                connection.execute(
                    """
                    UPDATE public.conversation_ownership
                    SET status = 'active', updated_at = NOW()
                    WHERE conversation_id = %s AND status = 'processing'
                    """,
                    (c_id,),
                )

    return len(reaped)
