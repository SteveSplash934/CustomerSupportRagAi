import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from src.core.constants import MessageRole, SessionStatus


class SessionCreateDTO(BaseModel):
    session_id: str = Field(..., description="Unique UUID for chat session")


class SessionResponseDTO(BaseModel):
    id: str
    session_id: str
    status: SessionStatus
    created_at: datetime
    updated_at: datetime


class ChatMessageCreateDTO(BaseModel):
    session_id: str
    role: MessageRole
    content: str
    tool_call_id: str | None = None


class ChatMessageResponseDTO(BaseModel):
    id: int
    session_id: str
    role: MessageRole
    content: str
    tool_call_id: str | None = None
    trace_id: str | None = None
    created_at: datetime


class WebSocketChatMessage(BaseModel):
    session_id: str
    user_prompt: str = Field(..., min_length=1)
    trace_id: str | None = None


class ChatCompletionRequest(BaseModel):
    user_prompt: str = Field(..., min_length=1, max_length=20_000)
    session_id: uuid.UUID | None = Field(
        default=None,
        description="Existing chat session UUID; a new session is created when omitted",
    )
    stream: bool = Field(
        default=False,
        description="Return Server-Sent Events instead of one JSON response",
    )

    @field_validator("user_prompt")
    @classmethod
    def strip_user_prompt(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("user_prompt must not be blank")
        return normalized


class WebSocketDeltaEvent(BaseModel):
    event: Literal["message_delta"] = "message_delta"
    content: str


class WebSocketSystemActionEvent(BaseModel):
    event: Literal["system_action"] = "system_action"
    action: str
    message: str
