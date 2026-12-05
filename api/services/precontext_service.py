import logging
from customer_support.workflow import generate_precontext
from psycopg.types.json import Jsonb

logger = logging.getLogger(__name__)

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


def get_customer_history_precontext(
    pool,
    user_id: str,
    company_id: str,
    exclude_conversation_id: str | None = None,
    limit: int = 3,
) -> list[dict]:
    """
    Retrieve completed/escalated request summaries across prior conversations
    belonging to the same authenticated user and company.
    """
    if not pool or not hasattr(pool, "connection") or not user_id or not company_id:
        return []

    query = """
        SELECT
            cp.conversation_id,
            cp.request_id,
            cp.original_query,
            cp.intent,
            cp.summary,
            cp.created_at,
            co.status AS conversation_status
        FROM public.conversation_precontext cp
        JOIN public.conversation_ownership co
          ON cp.conversation_id = co.conversation_id
        WHERE co.user_id = %s
          AND co.company_id = %s
    """
    params: list = [user_id, company_id]

    if exclude_conversation_id:
        query += " AND cp.conversation_id <> %s"
        params.append(exclude_conversation_id)

    query += " ORDER BY cp.created_at DESC LIMIT %s"
    params.append(limit)

    try:
        with pool.connection() as connection:
            rows = connection.execute(query, tuple(params)).fetchall() or []
            return [r for r in rows if isinstance(r, dict)]
    except Exception as exc:
        logger.debug("Unable to fetch cross-conversation customer history: %s", exc)
        return []