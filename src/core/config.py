from enum import Enum
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class EnvironmentType(str, Enum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    # General
    ENVIRONMENT: EnvironmentType = EnvironmentType.PRODUCTION
    LOG_LEVEL: str = "INFO"

    # PostgreSQL / pgvector
    DB_URL: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/rag_db",
        description="Async PostgreSQL connection string using asyncpg driver",
    )

    # Redis Streams
    REDIS_URL: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL for pub/sub and stream queues",
    )

    # OpenRouter API (Inference & Embeddings)
    OPENROUTER_API_KEY: str = Field(
        default="",
        description="API Key for OpenRouter inference and embeddings provider",
    )
    INFERENCE_MODEL: str = Field(
        default="google/gemma-4-26b-a4b",
        description="OpenRouter model for LLM inference and tool-calling",
    )
    EMBEDDING_MODEL: str = Field(
        default="nvidia/nemotron-embed",
        description="OpenRouter model for generating 1024-dim vector embeddings",
    )

    # Cloudflare R2 (Object Storage)
    STORAGE_PROVIDER: str = Field(default="r2", description="Storage provider identifier")
    R2_ACCOUNT_ID: str = Field(default="", description="Cloudflare Account ID")
    R2_ACCESS_KEY_ID: str = Field(default="", description="Cloudflare R2 Access Key ID")
    R2_SECRET_ACCESS_KEY: str = Field(default="", description="Cloudflare R2 Secret Access Key")
    R2_BUCKET_NAME: str = Field(default="support-rag-knowledge-base", description="R2 Bucket Name")
    R2_ENDPOINT_URL: str = Field(
        default="",
        description="S3-compatible endpoint URL for Cloudflare R2",
    )

    # Webhook Security
    GITHUB_WEBHOOK_SECRET: str = Field(
        default="",
        description="SHA-256 HMAC secret key for validating GitHub webhook payloads",
    )


settings = Settings()