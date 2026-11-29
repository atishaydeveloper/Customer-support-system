def save_messages(
    pool,
    conversation_id: str,
    request_id: str | None,
    messages: list[dict],
) -> list[dict]:
    """
    Persist customer-visible messages in chronological insertion order.

    Sequence allocation is serialized using a row-level lock on the
    parent conversation.
    """

    if not messages:
        return []

    saved_messages = []

    with pool.connection() as connection:
        with connection.transaction():

            # Serialize message writes within this conversation.
            conversation = connection.execute(
                """
                SELECT conversation_id
                FROM public.conversation_ownership
                WHERE conversation_id = %s
                FOR UPDATE
                """,
                (conversation_id,),
            ).fetchone()

            if not conversation:
                raise ValueError("Conversation does not exist.")

            # Find the latest allocated sequence number.
            result = connection.execute(
                """
                SELECT COALESCE(MAX(sequence_number), 0) AS last_sequence
                FROM public.conversation_messages
                WHERE conversation_id = %s
                """,
                (conversation_id,),
            ).fetchone()

            next_sequence = result["last_sequence"] + 1

            # Prevent duplicate message inserts caused by API retries
            if request_id is not None:
                existing_for_request = connection.execute(
                    """
                    SELECT message_id, sequence_number, role, content, storage_path, created_at
                    FROM public.conversation_messages
                    WHERE conversation_id = %s
                      AND request_id = %s
                    ORDER BY sequence_number ASC
                    """,
                    (conversation_id, request_id),
                ).fetchall()
                if existing_for_request:
                    existing_tuples = [(m["role"], m["content"]) for m in existing_for_request]
                    new_tuples = [(m["role"], str(m.get("content", ""))) for m in messages]
                    if len(existing_tuples) >= len(new_tuples) and existing_tuples[-len(new_tuples):] == new_tuples:
                        return existing_for_request[-len(new_tuples):]

            for message in messages:

                role = message["role"]

                if role not in ("user", "assistant"):
                    raise ValueError(f"Invalid message role: {role}")

                content = message.get("content", "")

                if not isinstance(content, str):
                    content = str(content)

                result = connection.execute(
                    """
                    INSERT INTO public.conversation_messages (
                        conversation_id,
                        request_id,
                        sequence_number,
                        role,
                        content,
                        storage_path
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING message_id, sequence_number, created_at
                    """,
                    (
                        conversation_id,
                        request_id,
                        next_sequence,
                        role,
                        content,
                        message.get("storage_path"),
                    ),
                ).fetchone()

                saved_messages.append(result)
                next_sequence += 1

    return saved_messages


def get_conversation_messages(
    pool,
    conversation_id: str,
) -> list[dict]:
    """
    Retrieve the complete customer-facing conversation transcript.
    """

    with pool.connection() as connection:
        results = connection.execute(
            """
            SELECT
                message_id,
                request_id,
                sequence_number,
                role,
                content,
                storage_path,
                created_at
            FROM public.conversation_messages
            WHERE conversation_id = %s
            ORDER BY sequence_number ASC
            """,
            (conversation_id,),
        ).fetchall()

    return results


def get_request_messages(
    pool,
    request_id: str,
) -> list[dict]:
    """
    Retrieve messages associated with an individual request.
    """

    with pool.connection() as connection:
        results = connection.execute(
            """
            SELECT
                message_id,
                conversation_id,
                sequence_number,
                role,
                content,
                storage_path,
                created_at
            FROM public.conversation_messages
            WHERE request_id = %s
            ORDER BY sequence_number ASC
            """,
            (request_id,),
        ).fetchall()

    return results


def get_last_assistant_message_for_request(
    pool,
    request_id: str,
) -> str | None:
    """
    Retrieve the latest assistant message for an individual request.
    Useful for extracting the pending question asked to the customer.
    """

    with pool.connection() as connection:
        result = connection.execute(
            """
            SELECT content
            FROM public.conversation_messages
            WHERE request_id = %s
              AND role = 'assistant'
            ORDER BY sequence_number DESC
            LIMIT 1
            """,
            (request_id,),
        ).fetchone()

    return result["content"] if result else None
