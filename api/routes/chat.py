import logging

from pydantic import ValidationError
from starlette.datastructures import UploadFile as StarletteUploadFile
from fastapi import (
    APIRouter,
    HTTPException,
    Depends,
    Request,
    Query,
)
from fastapi.responses import StreamingResponse
from customer_support.api.schemas.requests import (
    StartConversationRequest,
    ContinueConversationRequest,
)
from customer_support.api.schemas.responses import (
    ChatResponse,
    ConversationHistoryResponse,
    ConversationDetailResponse,
)
from customer_support.api.services.auth import get_current_user

from customer_support.api.services.ownership_service import (
    get_user_conversations,
)

from customer_support.api.services.chat_service import (
    start_conversation,
    stream_start_conversation,
    continue_conversation,
    stream_continue_conversation,
    get_conversation_detail,
    ConversationNotFoundError,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/conversations",
    tags=["Conversations"],
)

MAX_IMAGE_SIZE = 5 * 1024 * 1024

ALLOWED_CONTENT_TYPES = {
    "image/png",
    "image/jpeg",
}


async def parse_chat_request(http_request: Request, schema):
    """
    Parse either JSON or multipart/form-data chat requests.

    Returns:
        validated request model,
        image bytes (or None),
        image content type (or None)
    """

    content_type = http_request.headers.get(
        "content-type", ""
    ).lower()

    image_bytes = None
    image_content_type = None

    if content_type.startswith("application/json"):

        try:
            payload = await http_request.json()
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail="Invalid JSON request body.",
            ) from exc

        if not isinstance(payload, dict):
            raise HTTPException(
                status_code=422,
                detail="Request body must be a JSON object.",
            )

    elif content_type.startswith("multipart/form-data"):

        try:
            form = await http_request.form()
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail="Invalid multipart request.",
            ) from exc

        message = form.get("message", "")

        if message is None:
            message = ""

        if not isinstance(message, str):
            raise HTTPException(
                status_code=422,
                detail="Message must be a string.",
            )

        payload = {
            "message": message,
        }

        if "conversation_id" in form:
            conv_val = form["conversation_id"]
            if not isinstance(conv_val, str):
                raise HTTPException(
                    status_code=422,
                    detail="conversation_id must be a string.",
                )
            payload["conversation_id"] = conv_val

        if "company_id" in form:
            comp_val = form["company_id"]
            if isinstance(comp_val, str) and comp_val.strip():
                payload["company_id"] = comp_val.strip()

        if "idempotency_key" in form:
            idem_val = form["idempotency_key"]
            if isinstance(idem_val, str) and idem_val.strip():
                payload["idempotency_key"] = idem_val.strip()

        image_file = form.get("image")

        if image_file is not None:

            if not isinstance(image_file, StarletteUploadFile):
                raise HTTPException(
                    status_code=422,
                    detail="Invalid image upload.",
                )

            try:
                image_content_type = image_file.content_type

                if image_content_type not in ALLOWED_CONTENT_TYPES:
                    raise HTTPException(
                        status_code=415,
                        detail="Only PNG and JPEG images are supported.",
                    )

                image_bytes = await image_file.read(
                    MAX_IMAGE_SIZE + 1
                )

                if len(image_bytes) > MAX_IMAGE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="Image cannot exceed 5 MB.",
                    )

                if not image_bytes:
                    raise HTTPException(
                        status_code=422,
                        detail="Uploaded image is empty.",
                    )

            finally:
                await image_file.close()

    else:
        raise HTTPException(
            status_code=415,
            detail="Unsupported content type. Use JSON or multipart/form-data.",
        )

    try:
        validated_request = schema(**payload)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=exc.errors(),
        ) from exc

    if not validated_request.message.strip() and image_bytes is None:
        raise HTTPException(
            status_code=422,
            detail="Provide a message or an image.",
        )

    return (
        validated_request,
        image_bytes,
        image_content_type,
    )

@router.post("", response_model=ChatResponse)
async def create_conversation(
    http_request: Request,
    current_user: dict = Depends(get_current_user),
):
    try:
        request, image_bytes, image_content_type = (
            await parse_chat_request(
                http_request,
                StartConversationRequest,
            )
        )

        return start_conversation(
            request=request,
            pool=http_request.app.state.db_pool,
            current_user=current_user,
            image_bytes=image_bytes,
            image_content_type=image_content_type,
        )

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Failed to start conversation")

        raise HTTPException(
            status_code=500,
            detail="Failed to start conversation.",
        ) from exc

@router.post("/stream")
async def create_conversation_stream(
    http_request: Request,
    current_user: dict = Depends(get_current_user),
):
    try:
        request, image_bytes, image_content_type = (
            await parse_chat_request(
                http_request,
                StartConversationRequest,
            )
        )

        event_generator = stream_start_conversation(
            request=request,
            pool=http_request.app.state.db_pool,
            current_user=current_user,
            image_bytes=image_bytes,
            image_content_type=image_content_type,
        )

        return StreamingResponse(
            event_generator,
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Failed to start streaming conversation")

        raise HTTPException(
            status_code=500,
            detail="Failed to start conversation.",
        ) from exc

@router.post("/continue", response_model=ChatResponse)
async def continue_chat(
    http_request: Request,
    current_user: dict = Depends(get_current_user),
):
    conversation_id = None

    try:
        request, image_bytes, image_content_type = (
            await parse_chat_request(
                http_request,
                ContinueConversationRequest,
            )
        )

        conversation_id = request.conversation_id

        return continue_conversation(
            request=request,
            pool=http_request.app.state.db_pool,
            current_user=current_user,
            image_bytes=image_bytes,
            image_content_type=image_content_type,
        )

    except HTTPException:
        raise

    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Failed to continue conversation: %s",
            conversation_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Internal server error while continuing conversation.",
        ) from exc


@router.post("/continue/stream")
async def continue_conversation_stream(
    http_request: Request,
    current_user: dict = Depends(get_current_user),
):
    try:
        request, image_bytes, image_content_type = (
            await parse_chat_request(
                http_request,
                ContinueConversationRequest,
            )
        )

        event_generator = stream_continue_conversation(
            request=request,
            pool=http_request.app.state.db_pool,
            current_user=current_user,
            image_bytes=image_bytes,
            image_content_type=image_content_type,
        )

        return StreamingResponse(
            event_generator,
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    except HTTPException:
        raise

    except ValueError as exc:
        raise HTTPException(
            422,
            detail=str(exc),
        ) from exc

    except ConversationNotFoundError as exc:
        raise HTTPException(
            404,
            detail="Conversation not found.",
        ) from exc

    except Exception as exc:
        logger.exception("Failed to stream conversation continuation")

        raise HTTPException(
            500,
            detail="Failed to continue conversation.",
        ) from exc

@router.get("", response_model=ConversationHistoryResponse)
def list_conversations(
    http_request: Request,
    current_user: dict = Depends(get_current_user),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    try:
        pool = http_request.app.state.db_pool

        conversations = get_user_conversations(
            pool=pool,
            user_id=current_user["id"],
            limit=limit + 1,
            offset=offset,
        )

        has_more = len(conversations) > limit

        conversations = conversations[:limit]

        return ConversationHistoryResponse(
            conversations=conversations,
            limit=limit,
            offset=offset,
            has_more=has_more,
        )

    except Exception as exc:
        logger.exception("Failed to retrieve conversation history")

        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve conversation history.",
        ) from exc


@router.get("/{conversation_id}", response_model=ConversationDetailResponse)
def retrieve_conversation(
    conversation_id: str,
    http_request: Request,
    current_user: dict = Depends(get_current_user),
):
    try:
        return get_conversation_detail(
            conversation_id=conversation_id,
            pool=http_request.app.state.db_pool,
            user_id=current_user["id"],
        )

    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found.",
        ) from exc

    except Exception as exc:
        logger.exception(
            "Failed to retrieve conversation: %s",
            conversation_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve conversation.",
        ) from exc