def register_conversation(
    pool,
    conversation_id: str,
    user_id: str,
    company_id: str = "crackers",
    customer_name: str | None = None,
    customer_email: str | None = None,
) -> None:
    """
    Associate a conversation with its authenticated owner and target company.
    """

    with pool.connection() as connection:
        connection.execute(
            """
            INSERT INTO public.conversation_ownership
                (conversation_id, user_id, company_id, customer_name, customer_email)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (conversation_id, user_id, company_id, customer_name, customer_email),
        )


def verify_conversation_owner(
    pool,
    conversation_id: str,
    user_id: str,
) -> bool:
    """
    Check whether the authenticated user owns the conversation.
    """

    with pool.connection() as connection:
        result = connection.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM public.conversation_ownership
                WHERE conversation_id = %s
                  AND user_id = %s
            ) AS is_owner
            """,
            (conversation_id, user_id),
        ).fetchone()

    return result["is_owner"]


def get_user_conversations(
    pool,
    user_id: str,
    limit: int = 20,
    offset: int = 0,
) -> list[dict]:
    """
    Retrieve conversations belonging to an authenticated user.
    """

    with pool.connection() as connection:
        results = connection.execute(
            """
            SELECT
                conversation_id,
                created_at,
                updated_at,
                status,
                last_message_preview,
                company_id
            FROM public.conversation_ownership
            WHERE user_id = %s
            ORDER BY updated_at DESC
            LIMIT %s OFFSET %s
            """,
            (user_id, limit, offset),
        ).fetchall()

    return results


def update_conversation_metadata(
    pool,
    conversation_id: str,
    status: str,
    last_message_preview: str | None,
) -> None:
    """
    Update conversation activity metadata.
    """

    with pool.connection() as connection:
        connection.execute(
            """
            UPDATE public.conversation_ownership
            SET
                status = %s,
                last_message_preview = %s,
                updated_at = NOW()
            WHERE conversation_id = %s
            """,
            (
                status,
                last_message_preview,
                conversation_id,
            ),
        )

def get_conversation_metadata(
    pool,
    conversation_id: str,
    user_id: str,
) -> dict | None:
    """
    Retrieve conversation metadata only if the user owns the conversation.
    """

    with pool.connection() as connection:
        result = connection.execute(
            """
            SELECT
                conversation_id,
                created_at,
                updated_at,
                status,
                last_message_preview,
                company_id
            FROM public.conversation_ownership
            WHERE conversation_id = %s
              AND user_id = %s
            """,
            (conversation_id, user_id),
        ).fetchone()

    return result