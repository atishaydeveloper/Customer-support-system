from pydantic import BaseModel, Field


class StartConversationRequest(BaseModel):
    message: str = Field(default="", min_length=0, max_length=500)
    company_id: str | None = Field(default="crackers", max_length=100)
    idempotency_key: str | None = Field(default=None, max_length=128)


class ContinueConversationRequest(BaseModel):
    conversation_id: str
    message: str = Field(default="", min_length=0, max_length=500)
    idempotency_key: str | None = Field(default=None, max_length=128)
