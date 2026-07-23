import pytest
from src.agent.circuit_breaker import CircuitBreakerOpenException, DistributedCircuitBreaker
from src.agent.vector_search import VectorSearchEngine
from src.core.models.document import DocumentChunk


def test_vector_search_context_builder():
    chunks = [
        DocumentChunk(
            id=1,
            repository_name="docs",
            file_path="billing.md",
            content="Refunds are allowed within 30 days.",
            embedding=[0.0] * 1024,
        )
    ]
    engine = VectorSearchEngine(db_session=None)  # type: ignore
    context = engine.build_rag_context(chunks)

    assert "Documentation Excerpt 1" in context
    assert "Refunds are allowed within 30 days." in context


@pytest.mark.asyncio
async def test_circuit_breaker_trips_to_open():
    cb = DistributedCircuitBreaker(failure_threshold=2, recovery_time=10.0)

    async def failing_call():
        raise RuntimeError("API Outage")

    # Failure 1
    with pytest.raises(RuntimeError):
        await cb.call(failing_call)

    # Failure 2 (reaches threshold)
    with pytest.raises(RuntimeError):
        await cb.call(failing_call)

    # Circuit should now be OPEN
    with pytest.raises(CircuitBreakerOpenException):
        await cb.call(failing_call)