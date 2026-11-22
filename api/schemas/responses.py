from datetime import datetime
from typing import Optional, Any, Literal
from uuid import UUID

from pydantic import BaseModel


class ChatResponse(BaseModel):
    conversation_id: str
    status: str
    message: Optional[str] = None
    requires_input: bool = False
    input_metadata: Optional[dict[str, Any]] = None


class ConversationHistoryItem(BaseModel):
    conversation_id: UUID
    created_at: datetime
    updated_at: datetime
    status: str
    last_message_preview: Optional[str] = None


class ConversationHistoryResponse(BaseModel):
    conversations: list[ConversationHistoryItem]
    limit: int
    offset: int
    has_more: bool


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    image_url: Optional[str] = None


class ConversationDetailResponse(BaseModel):
    conversation_id: UUID
    status: str
    created_at: datetime
    updated_at: datetime
    messages: list[ConversationMessage]