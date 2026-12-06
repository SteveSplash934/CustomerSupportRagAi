import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.models.document import DocumentChunk

logger = logging.getLogger(__name__)


class VectorSearchEngine:
    """Read-only semantic vector search engine querying pgvector in PostgreSQL."""

    def __init__(self, db_session: AsyncSession) -> None:
        self.db = db_session

    async def search_similar_chunks(
        self, prompt_embedding: list[float], limit: int = 10
    ) -> list[tuple[DocumentChunk, float]]:
        """Executes top-k similarity search using cosine distance operator (<=>) and logs distance scores."""
        distance_expr = DocumentChunk.embedding.cosine_distance(prompt_embedding).label(
            "distance"
        )
        stmt = select(DocumentChunk, distance_expr).order_by(distance_expr).limit(limit)
        result = await self.db.execute(stmt)
        rows = list(result.all())

        logger.info(f"=== Vector Search Results (Retrieved Top-{len(rows)} Chunks) ===")
        retrieved_items: list[tuple[DocumentChunk, float]] = []

        for chunk, distance in rows:
            similarity = max(0.0, 1.0 - float(distance))
            logger.info(
                f"Chunk ID: {chunk.id:3d} | File: {chunk.file_path[:40]:40s} | "
                f"Distance: {distance:.4f} | Similarity: {similarity * 100:.1f}%"
            )
            if similarity >= settings.RETRIEVAL_MIN_SIMILARITY:
                retrieved_items.append((chunk, float(distance)))
            else:
                logger.info(
                    "Excluded chunk %s below %.1f%% similarity threshold",
                    chunk.id,
                    settings.RETRIEVAL_MIN_SIMILARITY * 100,
                )

        logger.info("===============================================================")
        return retrieved_items

    def build_rag_context(self, items: list[Any]) -> str:
        """Formats retrieved chunks into clean structured context for the LLM prompt."""
        if not items:
            return "No matching internal documentation found."

        context_blocks = []
        for i, item in enumerate(items, 1):
            chunk = item[0] if isinstance(item, tuple) else item
            context_blocks.append(
                f"--- Documentation Excerpt {i} (Source: {chunk.file_path}) ---\n"
                f"{chunk.content}\n"
            )
        return "\n".join(context_blocks)
