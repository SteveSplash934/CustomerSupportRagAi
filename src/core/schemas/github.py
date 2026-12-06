import re

from pydantic import BaseModel, Field, field_validator


class GitHubSyncRequest(BaseModel):
    repository: str = Field(
        ...,
        description="GitHub repository in owner/name form",
        examples=["SteveSplash934/CustomerSupportRagAi"],
    )
    ref: str = Field(default="main", min_length=1, max_length=255)

    @field_validator("repository")
    @classmethod
    def validate_repository(cls, value: str) -> str:
        normalized = value.strip()
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", normalized):
            raise ValueError("repository must use the 'owner/name' format")
        return normalized

    @field_validator("ref")
    @classmethod
    def validate_ref(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized or ".." in normalized or normalized.startswith("/"):
            raise ValueError("ref is invalid")
        return normalized
