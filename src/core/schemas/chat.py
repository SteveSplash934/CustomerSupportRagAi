from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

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


class WebSocketDeltaEvent(BaseModel):
    event: Literal["message_delta"] = "message_delta"
    content: str


class WebSocketSystemActionEvent(BaseModel):
    event: Literal["system_action"] = "system_action"
    action: str
    message: str
