from typing import Any, Literal
from pydantic import BaseModel, Field


class GitHubWebhookPayload(BaseModel):
    repository_name: str
    file_path: str
    action: Literal["added", "modified", "removed"]
    content: str | None = None
    trace_id: str | None = None


class ManualFileUploadDTO(BaseModel):
    file_name: str
    content_type: str
    file_bytes_base64: str | None = None
    trace_id: str | None = None


class IngestionTaskEvent(BaseModel):
    task_id: str
    source_type: Literal["github_webhook", "manual_upload"]
    repository_name: str = "manual_upload"
    file_path: str
    action: Literal["upsert", "delete"]
    raw_content: str | None = None
    trace_id: str