import io
import uuid
import pytest
from unittest.mock import AsyncMock, patch
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from src.core.adapters.minio_adapter import MinIOAdapter
from src.core.database import AsyncSessionLocal
from src.core.models.document import DocumentChunk
from src.gateway.main import app
from src.ingestion.parser.markdown_parser import StructuralMarkdownParser
from src.ingestion.repository import IngestionRepository


@pytest.mark.asyncio
async def test_end_to_end_ingestion_and_vector_pipeline():
    # Sample markdown with text content under both H1 and H2 headers
    sample_content = b"""# Customer Support SLA

This document defines our operational service level agreements.

## Response Times

Critical tickets must be responded to within 15 minutes.
"""
    file_payload = {"file": ("sla.md", io.BytesIO(sample_content), "text/markdown")}

    # Mock MinIO upload_file to run without needing an active MinIO daemon
    with patch.object(
        MinIOAdapter, "upload_file", new_callable=AsyncMock
    ) as mock_upload:
        mock_upload.return_value = "manual_uploads/test_sla.md"

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as ac:
            upload_response = await ac.post("/api/v1/files/upload", files=file_payload)

    assert upload_response.status_code == 201
    upload_data = upload_response.json()
    assert upload_data["success"] is True
    file_key = upload_data["data"]["file_key"]

    # 2. Simulate Ingestion Worker Parsing & Vector Database Save
    parser = StructuralMarkdownParser()
    chunks = parser.parse(sample_content.decode("utf-8"))
    assert len(chunks) == 2

    mock_vector = [0.01] * 1024
    chunks_with_vectors = [(c.content, mock_vector) for c in chunks]

    async with AsyncSessionLocal() as session:
        repo = IngestionRepository(session)
        await repo.delete_existing_chunks("manual_uploads", file_key)
        inserted_count = await repo.save_chunks(
            "manual_uploads", file_key, chunks_with_vectors
        )
        assert inserted_count == 2

        # Verify chunks exist in document_chunks table in PostgreSQL
        stmt = select(DocumentChunk).where(DocumentChunk.file_path == file_key)
        db_result = await session.execute(stmt)
        saved_chunks = list(db_result.scalars().all())
        assert len(saved_chunks) == 2
        assert (
            "[Header Context: Customer Support SLA > Response Times]"
            in saved_chunks[1].content
        )