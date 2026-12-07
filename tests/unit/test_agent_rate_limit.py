import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.agent.worker import AgentWorker


@pytest.mark.asyncio
async def test_openrouter_rate_limit_is_acknowledged_without_retry():
    worker = AgentWorker()
    worker.redis_bus.redis = SimpleNamespace(xack=AsyncMock(), publish=AsyncMock())
    worker.redis_bus.retry_or_dead_letter = AsyncMock()
    payload = {"data": json.dumps({"trace_id": "trace-1"})}

    await worker._handle_rate_limit("1-0", payload, "session-1")

    worker.redis_bus.retry_or_dead_letter.assert_not_awaited()
    published = json.loads(worker.redis_bus.redis.publish.await_args.args[1])
    assert published["code"] == "AI_PROVIDER_RATE_LIMITED"
    assert published["attempt_count"] == 1
