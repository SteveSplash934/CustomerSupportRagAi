import uuid
import pytest
from unittest.mock import AsyncMock

from src.agent.circuit_breaker import CircuitBreakerOpenException, DistributedCircuitBreaker
from src.agent.repository import AgentRepository
from src.core.constants import SessionStatus
from src.core.database import AsyncSessionLocal


@pytest.mark.asyncio
async def test_chaos_circuit_breaker_human_escalation_failover():
    # 1. Initialize Circuit Breaker with low threshold for testing
    cb = DistributedCircuitBreaker(failure_threshold=2, recovery_time=5.0)

    # 2. Create mock function simulating external LLM provider 500 error / outage
    mock_llm_call = AsyncMock(
        side_effect=RuntimeError("500 Internal Server Error: OpenRouter Down")
    )

    # Execute calls until Circuit Breaker trips to OPEN
    with pytest.raises(RuntimeError):
        await cb.call(mock_llm_call)

    with pytest.raises(RuntimeError):
        await cb.call(mock_llm_call)

    # Circuit Breaker must now be in OPEN state
    with pytest.raises(CircuitBreakerOpenException):
        await cb.call(mock_llm_call)

    # 3. Verify Human Escalation Fallback Protocol in Database using a valid UUID string
    test_session_id = str(uuid.uuid4())
    async with AsyncSessionLocal() as session:
        repo = AgentRepository(session)
        session_obj = await repo.get_or_create_session(test_session_id)
        assert session_obj.status == SessionStatus.AI_MANAGED

        # Trigger escalation failover
        await repo.update_session_status(
            test_session_id, SessionStatus.HUMAN_ESCALATED
        )

        updated_session = await repo.get_or_create_session(test_session_id)
        assert updated_session.status == SessionStatus.HUMAN_ESCALATED