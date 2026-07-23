import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from src.core.models.document import DocumentChunk

logger = logging.getLogger(__name__)


class VectorSearchEngine:
    """Read-only semantic vector search engine querying pgvector in PostgreSQL."""

    def __init__(self, db_session: AsyncSession) -> None:
        self.db = db_session

    async def search_similar_chunks(
        self, prompt_embedding: list[float], limit: int = 3
    ) -> list[DocumentChunk]:
        """Executes top-k similarity search using cosine distance operator (<=>)."""
        stmt = (
            select(DocumentChunk)
            .order_by(DocumentChunk.embedding.cosine_distance(prompt_embedding))
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        chunks = list(result.scalars().all())
        logger.info(
            f"Vector search retrieved {len(chunks)} relevant document chunks from pgvector"
        )
        return chunks

    def build_rag_context(self, chunks: list[DocumentChunk]) -> str:
        """Formats retrieved chunks into a structured Markdown context block for the LLM."""
        if not chunks:
            return "No matching internal documentation found."

        context_blocks = []
        for i, chunk in enumerate(chunks, 1):
            context_blocks.append(
                f"--- Documentation Excerpt {i} (Source: {chunk.file_path}) ---\n"
                f"{chunk.content}\n"
            )
        return "\n".join(context_blocks)