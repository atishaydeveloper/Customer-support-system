from customer_support.workflow import generate_precontext
from psycopg.types.json import Jsonb

def precontext(
    user_id: str,
    conversation_id: str,
    request_id: str,
    state: dict
) -> dict:
    """
    Generate historical context from a completed LangGraph workflow.
    """

    response = generate_precontext(state)

    return {
        "user_id": user_id,
        "conversation_id": conversation_id,
        "request_id": request_id,
        "original_query": response["original_query"],
        "intent": response["intent"],
        "summary": response["summary"]
    }


def save_precontext(pool, data: dict) -> None:
    """
    Persist a completed request's precontext summary.
    """

    with pool.connection() as connection:
        connection.execute(
            """
            INSERT INTO public.conversation_precontext (
                conversation_id,
                request_id,
                original_query,
                intent,
                summary
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (conversation_id, request_id)
            DO NOTHING
            """,
            (
                data["conversation_id"],
                data["request_id"],
                Jsonb(data["original_query"]),
                data["intent"],
                data["summary"]
            )
        )


def get_conversation_precontext(
    pool,
    conversation_id: str,
    limit: int = 10
) -> list[dict]:
    """
    Retrieve recent completed-request summaries for a conversation.
    """

    with pool.connection() as connection:
        results = connection.execute(
            """
            SELECT
                request_id,
                original_query,
                intent,
                summary,
                created_at
            FROM public.conversation_precontext
            WHERE conversation_id = %s
            ORDER BY created_at DESC
            LIMIT %s
            """,
            (conversation_id, limit)
        ).fetchall()

    return results