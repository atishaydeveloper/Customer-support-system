import json

import traceback

def _format_sse(event: str, data: dict) -> str:
    return (
        f"event: {event}\n"
        f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
    )

from uuid import uuid4

from langgraph.types import interrupt, Command
from langchain_core.messages import HumanMessage, AIMessage

from customer_support.api.schemas.requests import (
    StartConversationRequest,
    ContinueConversationRequest,
)
from customer_support.api.schemas.responses import (
    ChatResponse,
    ConversationDetailResponse,
    ConversationMessage,
)

from customer_support.api.services.ownership_service import (
    register_conversation,
    verify_conversation_owner,
    update_conversation_metadata,
    get_conversation_metadata,
)
from customer_support.api.services.storage_service import (
    create_image_signed_url,
)
from customer_support.api.services.image_processing_service import (
    process_uploaded_image,
)


def _build_customer_input(
    text: str,
    image_analysis: str | None = None,
) -> dict:
    text = text.strip()

    image_analysis = (
        image_analysis.strip()
        if image_analysis
        else ""
    )

    parts = []

    if text:
        parts.append(f"Customer message:\n{text}")

    if image_analysis:
        parts.append(
            f"Image analysis:\n{image_analysis}"
        )

    return {
        "text": text,
        "image_analysis": image_analysis,
        "combined_text": "\n\n".join(parts),
    }


def api_wait_for_customer(state: dict) -> dict:
    """
    Pause the workflow and wait for the customer's response.
    Supports text, image, or text with image.
    """

    messages = state.get("messages", [])

    if not messages:
        raise ValueError("Conversation history is empty.")

    followup_question = messages[-1].content

    customer_input = interrupt({
        "type": "customer_input_required",
        "message": followup_question,
        "max_length": 500,
        "accepts_image": True,
    })

    if not isinstance(customer_input, dict):
        raise ValueError("Invalid customer input.")

    query = customer_input.get("message", "")

    if not isinstance(query, str):
        raise ValueError("Customer response must be a string.")

    query = query.strip()

    storage_path = customer_input.get("storage_path")
    image_analysis = customer_input.get("image_analysis")

    if len(query) > 500:
        raise ValueError("Customer response cannot exceed 500 characters.")

    if storage_path is not None and not isinstance(storage_path, str):
        raise ValueError("Invalid image storage path.")

    if image_analysis is not None and not isinstance(image_analysis, str):
        raise ValueError("Invalid image analysis.")

    if not query and not storage_path:
        raise ValueError("Customer response must contain text or an image.")

    customer_message = HumanMessage(
        content=query,
        additional_kwargs={
            "storage_path": storage_path
        } if storage_path else {},
    )

    context_updates = []

    if query:
        context_updates.append({
            "agent": "customer",
            "message": query,
        })

    if image_analysis:
        context_updates.append({
            "agent": "image_analyser",
            "type": "image_analysis",
            "message": (
                "Analysis of the screenshot provided by the user:\n"
                + image_analysis
            ),
        })

    return {
        "messages": [customer_message],
        "customer_input": _build_customer_input(
            query,
            image_analysis,
        ),
        "context": state.get("context", []) + context_updates,
    }


def _get_config(conversation_id: str) -> dict:
    return {
        "configurable":{
            "thread_id": conversation_id
        }
    }

def _build_chat_response(
    conversation_id: str,
    result: dict,
) -> ChatResponse:
    # Check whether LangGraph paused for customer input.

    interrupts = result.get("__interrupt__", [])

    if interrupts:
        payload = interrupts[0].value

        return ChatResponse(
            conversation_id=conversation_id,
            status="awaiting_input",
            message=payload.get("message"),
            requires_input=True,
            input_metadata=payload,
        )

    # Extract the latest customer-facing assistant response.
    messages = result.get("messages", [])

    latest_message = next(
        (
            msg
            for msg in reversed(messages)
            if isinstance(msg, AIMessage)
        ),
        None,
    )

    # print("DEBUG — Latest message type:", type(latest_message))


    return ChatResponse(
        conversation_id=conversation_id,
        status=result.get("status") or "completed",
        message=latest_message.content if latest_message else None,
        requires_input=False,
    )

def _save_conversation_metadata(
    pool,
    conversation_id: str,
    response: ChatResponse,
) -> None:
    """
    Persist conversation status and latest message preview.
    """

    preview = response.message

    if preview:
        preview = preview[:200]

    update_conversation_metadata(
        pool=pool,
        conversation_id=conversation_id,
        status=response.status,
        last_message_preview=preview,
    )

def start_conversation(
    request: StartConversationRequest,
    pool,
    current_user: dict,
    *,
    image_bytes: bytes | None = None,
    image_content_type: str | None = None,
) -> ChatResponse:

    from customer_support.api.services.graph import api_graph

    user_id = current_user["id"]
    email = current_user.get("email")

    if not email:
        raise ValueError("Authenticated user email is missing.")

    query = (request.message or "").strip()

    if not query and image_bytes is None:
        raise ValueError("Customer message must contain text or an image.")

    user_metadata = current_user.get("user_metadata") or {}

    name = (
        user_metadata.get("full_name")
        or user_metadata.get("name")
        or "Customer"
    )

    conversation_id = str(uuid4())

    register_conversation(
        pool=pool,
        conversation_id=conversation_id,
        user_id=user_id,
    )

    image_result = None

    if image_bytes is not None:
        image_result = process_uploaded_image(
            image_bytes=image_bytes,
            content_type=image_content_type,
            user_id=user_id,
            conversation_id=conversation_id,
        )

    storage_path = (
        image_result["storage_path"]
        if image_result else None
    )

    image_analysis = (
        image_result["image_analysis"]
        if image_result else None
    )

    customer_message = HumanMessage(
        content=query,
        additional_kwargs={
            "storage_path": storage_path
        } if storage_path else {},
    )

    context = []

    if query:
        context.append({
            "agent": "customer",
            "message": query,
        })

    if image_analysis:
        context.append({
            "agent": "image_analyser",
            "type": "image_analysis",
            "message": (
                "Analysis of the screenshot provided by the user:\n"
                + image_analysis
            ),
        })

    initial_state = {
        "name": name,
        "email": email,
        "messages": [customer_message],
        "customer_input": _build_customer_input(
            query,
            image_analysis,
        ),
        "original_customer_input": _build_customer_input(
            query,
            image_analysis,
        ),
        "artifacts": [],
        "context": context,
        "collected_information": {},
        "unavailable_information": [],
        "asked_questions": [],
        "customer_effort": "moderate",
    }

    result = api_graph.invoke(
        initial_state,
        config=_get_config(conversation_id),
    )

    response = _build_chat_response(conversation_id, result)

    _save_conversation_metadata(
        pool=pool,
        conversation_id=conversation_id,
        response=response,
    )

    return response


def stream_start_conversation(
    request: StartConversationRequest,
    pool,
    current_user: dict,
    *,
    image_bytes: bytes | None = None,
    image_content_type: str | None = None,
):

    from customer_support.api.services.graph import api_graph

    user_id = current_user["id"]
    email = current_user.get("email")

    if not email:
        raise ValueError("Authenticated user email is missing.")

    query = (request.message or "").strip()
    print(
        f"[DEBUG] API input: query_length={len(query)}, "
        f"image_attached={image_bytes is not None}"
    )

    if not query and image_bytes is None:
        raise ValueError("Customer message must contain text or an image.")

    user_metadata = current_user.get("user_metadata") or {}

    name = (
        user_metadata.get("full_name")
        or user_metadata.get("name")
        or "Customer"
    )

    conversation_id = str(uuid4())

    register_conversation(
        pool=pool,
        conversation_id=conversation_id,
        user_id=user_id,
    )

    image_result = None

    if image_bytes is not None:
        image_result = process_uploaded_image(
            image_bytes=image_bytes,
            content_type=image_content_type,
            user_id=user_id,
            conversation_id=conversation_id,
        )

    storage_path = (
        image_result["storage_path"]
        if image_result else None
    )

    image_analysis = (
        image_result["image_analysis"]
        if image_result else None
    )

    customer_message = HumanMessage(
        content=query,
        additional_kwargs={
            "storage_path": storage_path
        } if storage_path else {},
    )

    context = []

    if query:
        context.append({
            "agent": "customer",
            "message": query,
        })

    if image_analysis:
        context.append({
            "agent": "image_analyser",
            "type": "image_analysis",
            "message": (
                "Analysis of the screenshot provided by the user:\n"
                + image_analysis
            ),
        })

    initial_state = {
        "name": name,
        "email": email,
        "messages": [customer_message],
        "customer_input": _build_customer_input(
            query,
            image_analysis,
        ),
        "original_customer_input": _build_customer_input(
            query,
            image_analysis,
        ),
        "artifacts": [],
        "context": context,
        "collected_information": {},
        "unavailable_information": [],
        "asked_questions": [],
        "customer_effort": "moderate",
    }

    config = _get_config(conversation_id)

    def event_generator():

        streamed_tokens = False

        yield _format_sse(
            "conversation_started",
            {"conversation_id": conversation_id},
        )

        try:
            for chunk in api_graph.stream(
                initial_state,
                config=config,
                stream_mode="custom",
                version="v2",
            ):

                if chunk.get("type") != "custom":
                    continue

                payload = chunk.get("data")

                if (
                    isinstance(payload, dict)
                    and payload.get("type") == "token"
                ):
                    streamed_tokens = True

                    yield _format_sse(
                        "token",
                        {
                            "content": payload.get("content", "")
                        },
                    )

            # Retrieve the final checkpoint after graph execution.
            snapshot = api_graph.get_state(config)

            result = dict(snapshot.values)

            interrupts = [
                interrupt
                for task in snapshot.tasks
                for interrupt in task.interrupts
            ]

            if interrupts:
                result["__interrupt__"] = interrupts

            response = _build_chat_response(
                conversation_id,
                result,
            )

            _save_conversation_metadata(
                pool=pool,
                conversation_id=conversation_id,
                response=response,
            )

            if response.requires_input:

                input_payload = {
                    "conversation_id": conversation_id,
                    "requires_input": True,
                    "input_metadata": response.input_metadata,
                }

                # Avoid sending the same response twice when it
                # has already been delivered through token events.
                if not streamed_tokens:
                    input_payload["message"] = response.message

                yield _format_sse(
                    "input_required",
                    input_payload,
                )

            yield _format_sse(
                "complete",
                {
                    "conversation_id": conversation_id,
                    "status": response.status,
                    "requires_input": response.requires_input,
                    **(
                        {"message": response.message}
                        if not streamed_tokens and not response.requires_input
                        and response.message
                        else {}
                    ),
                },
            )

        except Exception as exc:
            # Log the full traceback for backend debugging.
            print(f"Error while streaming conversation: {exc}")
            traceback.print_exc()

            # Keep internal exception details hidden from customers.
            yield _format_sse(
                "error",
                {
                    "message": "An error occurred while processing your message."
                },
            )

    return event_generator()

def continue_conversation(
    request: ContinueConversationRequest,
    pool,
    user_id: str,
    *,
    image_bytes: bytes | None = None,
    image_content_type: str | None = None,
) -> ChatResponse:

    from customer_support.api.services.graph import api_graph

    config = _get_config(request.conversation_id)

    is_owner = verify_conversation_owner(
        pool=pool,
        conversation_id=request.conversation_id,
        user_id=user_id,
    )

    if not is_owner:
        raise ConversationNotFoundError("Conversation not found.")

    state = api_graph.get_state(config)

    if not state.values:
        raise ConversationNotFoundError("Conversation not found.")

    if not state.tasks or not any(
        task.interrupts for task in state.tasks
    ):
        raise ValueError(
            "Conversation is not waiting for customer input."
        )

    query = (request.message or "").strip()

    if not query and image_bytes is None:
        raise ValueError("Customer message must contain text or an image.")

    image_result = None

    if image_bytes is not None:
        image_result = process_uploaded_image(
            image_bytes=image_bytes,
            content_type=image_content_type,
            user_id=user_id,
            conversation_id=request.conversation_id,
        )

    customer_input = {
        "message": query,
    }

    if image_result:
        customer_input["storage_path"] = image_result["storage_path"]
        customer_input["image_analysis"] = image_result["image_analysis"]

    result = api_graph.invoke(
        Command(resume=customer_input),
        config=config,
    )

    response = _build_chat_response(
        request.conversation_id,
        result,
    )

    _save_conversation_metadata(
        pool=pool,
        conversation_id=request.conversation_id,
        response=response,
    )

    return response

def stream_continue_conversation(
    request: ContinueConversationRequest,
    pool,
    user_id: str,
    *,
    image_bytes: bytes | None = None,
    image_content_type: str | None = None,
):

    from customer_support.api.services.graph import api_graph

    conversation_id = request.conversation_id
    config = _get_config(conversation_id)

    # 1. Verify conversation ownership.
    is_owner = verify_conversation_owner(
        pool=pool,
        conversation_id=conversation_id,
        user_id=user_id,
    )

    if not is_owner:
        raise ConversationNotFoundError("Conversation not found.")

    # 2. Verify that the conversation exists.
    state = api_graph.get_state(config)

    if not state.values:
        raise ConversationNotFoundError("Conversation not found.")

    # 3. Verify that the graph is waiting for customer input.
    if not state.tasks or not any(
        task.interrupts for task in state.tasks
    ):
        raise ValueError(
            "Conversation is not waiting for customer input."
        )

    # 4. Validate customer input.
    query = (request.message or "").strip()

    if not query and image_bytes is None:
        raise ValueError(
            "Customer message must contain text or an image."
        )

    # 5. Process optional image.
    image_result = None

    if image_bytes is not None:
        image_result = process_uploaded_image(
            image_bytes=image_bytes,
            content_type=image_content_type,
            user_id=user_id,
            conversation_id=conversation_id,
        )

    customer_input = {
        "message": query,
    }

    if image_result:
        customer_input["storage_path"] = image_result["storage_path"]
        customer_input["image_analysis"] = image_result["image_analysis"]

    # 6. Stream the resumed graph execution.
    def event_generator():

        streamed_tokens = False

        yield _format_sse(
            "conversation_resumed",
            {"conversation_id": conversation_id},
        )

        try:
            for chunk in api_graph.stream(
                Command(resume=customer_input),
                config=config,
                stream_mode="custom",
                version="v2",
            ):

                if chunk.get("type") != "custom":
                    continue

                payload = chunk.get("data")

                if (
                    isinstance(payload, dict)
                    and payload.get("type") == "token"
                ):
                    streamed_tokens = True

                    yield _format_sse(
                        "token",
                        {
                            "content": payload.get("content", "")
                        },
                    )

            # 7. Inspect the latest persisted graph state.
            snapshot = api_graph.get_state(config)

            result = dict(snapshot.values)

            interrupts = [
                interrupt
                for task in snapshot.tasks
                for interrupt in task.interrupts
            ]

            if interrupts:
                result["__interrupt__"] = interrupts

            response = _build_chat_response(
                conversation_id,
                result,
            )

            # 8. Persist updated conversation metadata.
            _save_conversation_metadata(
                pool=pool,
                conversation_id=conversation_id,
                response=response,
            )

            # 9. Handle another customer-input interrupt.
            if response.requires_input:

                input_payload = {
                    "conversation_id": conversation_id,
                    "requires_input": True,
                    "input_metadata": response.input_metadata,
                }

                if not streamed_tokens:
                    input_payload["message"] = response.message

                yield _format_sse(
                    "input_required",
                    input_payload,
                )

            # 10. Signal completion of this graph execution.
            yield _format_sse(
                "complete",
                {
                    "conversation_id": conversation_id,
                    "status": response.status,
                    "requires_input": response.requires_input,
                    **(
                        {"message": response.message}
                        if not streamed_tokens
                        and not response.requires_input
                        and response.message
                        else {}
                    ),
                },
            )

        except Exception as exc:
            print("Error while streaming conversation:", exc)

            yield _format_sse(
                "error",
                {
                    "message": (
                        "An error occurred while processing your message."
                    )
                },
            )

    return event_generator()

class ConversationNotFoundError(Exception):
    pass

def get_conversation_detail(
    conversation_id: str,
    pool,
    user_id: str,
) -> ConversationDetailResponse:

    from customer_support.api.services.graph import api_graph

    # Retrieve metadata only if the authenticated user owns the conversation.
    metadata = get_conversation_metadata(
        pool=pool,
        conversation_id=conversation_id,
        user_id=user_id,
    )

    if not metadata:
        raise ConversationNotFoundError("Conversation not found.")

    # Retrieve the persisted LangGraph checkpoint.
    state = api_graph.get_state(
        _get_config(conversation_id)
    )

    if not state.values:
        raise ConversationNotFoundError("Conversation not found.")

    # Extract the conversation transcript.
    messages = []

    for message in state.values.get("messages", []):

        if isinstance(message, HumanMessage):
            role = "user"

        elif isinstance(message, AIMessage):
            role = "assistant"

        else:
            continue

        content = message.content

        if not isinstance(content, str):
            content = str(content)

        # Retrieve the persistent storage path, if this message contains an image.
        additional_kwargs = getattr(message, "additional_kwargs", {}) or {}
        storage_path = additional_kwargs.get("storage_path")

        image_url = None

        if storage_path:
            image_url = create_image_signed_url(storage_path)

        messages.append(
            ConversationMessage(
                role=role,
                content=content,
                image_url=image_url,
            )
        )

    return ConversationDetailResponse(
        conversation_id=metadata["conversation_id"],
        status=metadata["status"],
        created_at=metadata["created_at"],
        updated_at=metadata["updated_at"],
        messages=messages,
    )