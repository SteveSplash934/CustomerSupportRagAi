import pytest
from src.agent.circuit_breaker import CircuitBreakerOpenException, DistributedCircuitBreaker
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