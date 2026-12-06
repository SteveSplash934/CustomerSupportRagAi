import uuid
from datetime import UTC, datetime

from pgvector.sqlalchemy import HALFVEC
from sqlalchemy import BigInteger, DateTime, String, Text
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.config import settings
from src.core.constants import IngestionStatus
from src.core.models.chat import Base


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    repository_name: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True
    )
    file_path: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(
        HALFVEC(settings.VECTOR_DIMENSION), nullable=False
    )


class IngestionTask(Base):
    __tablename__ = "ingestion_tasks"

    task_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    status: Mapped[IngestionStatus] = mapped_column(
        SQLEnum(
            IngestionStatus,
            name="ingestion_status_enum",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=IngestionStatus.QUEUED,
        nullable=False,
    )
    attempt_count: Mapped[int] = mapped_column(default=0, nullable=False)
    error_type: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )
