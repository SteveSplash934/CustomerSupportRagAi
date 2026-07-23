import logging
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession
from src.core.models.document import DocumentChunk

logger = logging.getLogger(__name__)


class IngestionRepository:
    """Write-only repository for document_chunks in PostgreSQL."""

    def __init__(self, db_session: AsyncSession) -> None:
        self.db = db_session

    async def delete_existing_chunks(self, repository_name: str, file_path: str) -> int:
        """Deletes existing vector chunks for a specific file to prevent duplicate context."""
        stmt = delete(DocumentChunk).where(
            DocumentChunk.repository_name == repository_name,
            DocumentChunk.file_path == file_path,
        )
        result = await self.db.execute(stmt)
        deleted_count = result.rowcount or 0
        logger.info(
            f"Deleted {deleted_count} stale chunks for repo '{repository_name}', path '{file_path}'"
        )
        return deleted_count

    async def save_chunks(
        self,
        repository_name: str,
        file_path: str,
        chunks_data: list[tuple[str, list[float]]],
    ) -> int:
        """Bulk inserts content chunks and their 1024-dim vector embeddings into document_chunks."""
        if not chunks_data:
            return 0

        objects = [
            DocumentChunk(
                repository_name=repository_name,
                file_path=file_path,
                content=content,
                embedding=vector,
            )
            for content, vector in chunks_data
        ]

        self.db.add_all(objects)
        await self.db.commit()
        inserted_count = len(objects)
        logger.info(
            f"Successfully saved {inserted_count} vector chunks for '{file_path}'"
        )
        return inserted_count