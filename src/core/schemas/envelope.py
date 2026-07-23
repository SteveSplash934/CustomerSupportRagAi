from datetime import datetime, timezone
from typing import Any, Generic, Literal, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class MetaData(BaseModel):
    version: str = "1.0"
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class SuccessEnvelope(BaseModel, Generic[T]):
    success: Literal[True] = True
    message: str
    meta: MetaData = Field(default_factory=MetaData)
    data: T | None = None


class ErrorDetail(BaseModel):
    code: str
    message: str
    trace_id: str


class ErrorEnvelope(BaseModel):
    success: Literal[False] = False
    error: ErrorDetail