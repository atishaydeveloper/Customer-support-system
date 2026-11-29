import os
from dotenv import load_dotenv

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from customer_support.api.services.request_service import create_request

from customer_support.api.services.message_service import (
    save_messages,
    get_conversation_messages,
    get_request_messages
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
        conversation_id = input(
            "Enter an existing conversation UUID: "
        ).strip()

        request_id = create_request(
            pool,
            conversation_id,
            {
                "text": "Test request-specific persistence",
                "combined_text": "Test request-specific persistence",
            },
        )

        print("\nCreated request:", request_id)

        messages = [
            {
                "role": "user",
                "content": "Which of my pending requests are you referring to?",
            },
            {
                "role": "assistant",
                "content": "Could you clarify whether you mean your technical support request or billing request?",
            },
        ]

        saved = save_messages(
            pool=pool,
            conversation_id=conversation_id,
            request_id=request_id,
            messages=messages,
        )

        print("\nSaved messages:")
        for message in saved:
            print(message)

        request_messages = get_request_messages(
            pool,
            request_id,
        )

        print("\nRequest-specific messages:")
        for message in request_messages:
            print(message)

        transcript = get_conversation_messages(
            pool,
            conversation_id,
        )

        print("\nConversation transcript:")
        for message in transcript:
            print(message)

    finally:
        pool.close()


if __name__ == "__main__":
    main()