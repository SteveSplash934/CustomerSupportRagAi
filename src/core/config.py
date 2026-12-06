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
        default="postgresql+asyncpg://postgres:postgrespassword@localhost:15433/rag_db",
        description="Async PostgreSQL connection string using asyncpg driver",
    )

    # Redis Streams
    REDIS_URL: str = Field(
        default="redis://localhost:16380/0",
        description="Redis connection URL for pub/sub and stream queues",
    )
    STREAM_MAX_ATTEMPTS: int = Field(default=3, ge=1)
    STREAM_CLAIM_IDLE_MS: int = Field(default=30_000, ge=1_000)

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
        default="nvidia/nemotron-3.5-embed-1b:free",
        description="OpenRouter model for generating 2048-dimensional vector embeddings",
    )

    # MinIO Object Storage
    STORAGE_PROVIDER: str = Field(
        default="minio", description="Storage provider identifier"
    )
    MINIO_ENDPOINT_URL: str = Field(
        default="http://localhost:19010",
        description="MinIO S3-compatible endpoint URL",
    )
    MINIO_ACCESS_KEY: str = Field(default="minioadmin", description="MinIO Access Key")
    MINIO_SECRET_KEY: str = Field(default="minioadmin", description="MinIO Secret Key")
    MINIO_BUCKET_NAME: str = Field(
        default="support-rag-knowledge-base", description="MinIO Bucket Name"
    )
    MINIO_SECURE: bool = Field(
        default=False, description="Use HTTPS for MinIO connection"
    )

    # Webhook Security
    GITHUB_WEBHOOK_SECRET: str = Field(
        default="",
        description="SHA-256 HMAC secret key for validating GitHub webhook payloads",
    )
    GITHUB_TOKEN: str = Field(
        default="",
        description="Optional GitHub token used for repository synchronization",
    )

    # Gateway response streaming
    CHAT_RESPONSE_TIMEOUT_SECONDS: float = Field(default=90.0, gt=0.0, le=300.0)

    # Vector Settings
    VECTOR_DIMENSION: int = Field(
        default=2048,
        description="Vector dimension matching the configured embedding model",
    )
    RETRIEVAL_MIN_SIMILARITY: float = Field(default=0.20, ge=0.0, le=1.0)


settings = Settings()
