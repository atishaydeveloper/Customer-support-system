import os
from dotenv import load_dotenv

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from customer_support.api.services.request_service import (
    create_request,
    update_request,
    get_request,
    get_conversation_requests,
    get_pending_requests,
)

load_dotenv()


def main():
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError("DATABASE_URL not configured.")

    pool = ConnectionPool(
        conninfo=database_url,
        min_size=1,
        max_size=2,
        kwargs={
            "autocommit": True,
            "prepare_threshold": 0,
            "row_factory": dict_row,
        },
    )

    try:
        conversation_id = input("Enter an existing conversation UUID: ").strip()

        original_query = {
            "text": "Test request for persistence",
            "combined_text": "Test request for persistence",
        }

        request_id = create_request(
            pool,
            conversation_id,
            original_query,
        )

        print("\nCreated request:", request_id)

        update_request(
            pool,
            request_id,
            status="awaiting_input",
            intent="General Inquiry",
        )

        print("\nUpdated request.")

        request = get_request(pool, request_id)
        print("\nIndividual request:", request)

        requests = get_conversation_requests(pool, conversation_id)
        print("\nConversation requests:", requests)

        pending = get_pending_requests(pool, conversation_id)
        print("\nPending requests:", pending)

        update_request(
            pool,
            request_id,
            status="completed",
        )

        print("\nRequest marked completed.")

    finally:
        pool.close()


if __name__ == "__main__":
    main()