from unittest.mock import AsyncMock

import pytest

from src.agent.circuit_breaker import (
    CircuitBreakerOpenException,
    DistributedCircuitBreaker,
)
from src.agent.prompts import build_system_prompt
from src.agent.vector_search import VectorSearchEngine
from src.core.models.document import DocumentChunk


def test_vector_search_context_builder():
    chunks = [
        DocumentChunk(
            id=1,
            repository_name="docs",
            file_path="billing.md",
            content="Refunds are allowed within 30 days.",
            embedding=[0.0] * 2048,
        )
    ]
    engine = VectorSearchEngine(db_session=None)  # type: ignore
    context = engine.build_rag_context(chunks)

    assert "Documentation Excerpt 1" in context
    assert "Refunds are allowed within 30 days." in context
    assert "Source: billing.md" in context


@pytest.mark.asyncio
async def test_vector_search_excludes_chunks_below_similarity_threshold(monkeypatch):
    chunk = DocumentChunk(
        id=2,
        repository_name="docs",
        file_path="unrelated.md",
        content="Unrelated content",
        embedding=[0.0] * 2048,
    )
    result = type("Result", (), {"all": lambda self: [(chunk, 0.81)]})()
    db = type("Database", (), {"execute": AsyncMock(return_value=result)})()
    monkeypatch.setattr(
        "src.agent.vector_search.settings.RETRIEVAL_MIN_SIMILARITY", 0.20
    )

    items = await VectorSearchEngine(db).search_similar_chunks([0.0] * 2048)

    assert items == []


def test_system_prompt_builder_structure():
    rag_context = "Eligible electronics come with a 12-month warranty."
    prompt = build_system_prompt(rag_context)

    # Core persona and direct speech requirements
    assert "Customer Support Representative" in prompt
    assert 'second-person language ("you", "your")' in prompt
    assert "Based on the documentation" in prompt  # In forbidden meta-phrases list
    assert "DOCUMENTATION CONTEXT:" in prompt
    assert rag_context in prompt


@pytest.mark.asyncio
async def test_circuit_breaker_trips_to_open():
    cb = DistributedCircuitBreaker(failure_threshold=2, recovery_time=10.0)

    async def failing_call():
        raise RuntimeError("API Outage")

    with pytest.raises(RuntimeError):
        await cb.call(failing_call)

    with pytest.raises(RuntimeError):
        await cb.call(failing_call)

    with pytest.raises(CircuitBreakerOpenException):
        await cb.call(failing_call)
