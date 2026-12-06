import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from src.core.adapters.redis_bus_adapter import RedisBusAdapter
from src.core.config import settings


@pytest.mark.asyncio
async def test_failed_event_is_requeued_before_retry_limit(monkeypatch):
    monkeypatch.setattr(settings, "STREAM_MAX_ATTEMPTS", 3)
    adapter = RedisBusAdapter()
    adapter.redis = SimpleNamespace(
        xadd=AsyncMock(return_value="2-0"),
        xack=AsyncMock(return_value=1),
    )

    dead_lettered, attempts = await adapter.retry_or_dead_letter(
        stream_name="stream:test",
        group_name="group:test",
        dead_letter_stream="stream:test:dlq",
        message_id="1-0",
        payload={"attempt_count": 0, "task_id": "task-1"},
        error=RuntimeError("temporary failure"),
    )

    assert dead_lettered is False
    assert attempts == 1
    stream, fields = adapter.redis.xadd.await_args.args
    assert stream == "stream:test"
    retried = json.loads(fields["data"])
    assert retried["attempt_count"] == 1
    assert retried["last_error"]["error_type"] == "RuntimeError"
    adapter.redis.xack.assert_awaited_once_with("stream:test", "group:test", "1-0")


@pytest.mark.asyncio
async def test_failed_event_moves_to_dead_letter_at_retry_limit(monkeypatch):
    monkeypatch.setattr(settings, "STREAM_MAX_ATTEMPTS", 3)
    adapter = RedisBusAdapter()
    adapter.redis = SimpleNamespace(
        xadd=AsyncMock(return_value="3-0"),
        xack=AsyncMock(return_value=1),
    )

    dead_lettered, attempts = await adapter.retry_or_dead_letter(
        stream_name="stream:test",
        group_name="group:test",
        dead_letter_stream="stream:test:dlq",
        message_id="2-0",
        payload={"attempt_count": 2, "task_id": "task-1"},
        error=ValueError("permanent failure"),
    )

    assert dead_lettered is True
    assert attempts == 3
    stream, fields = adapter.redis.xadd.await_args.args
    assert stream == "stream:test:dlq"
    assert json.loads(fields["error"])["original_message_id"] == "2-0"
    assert fields["attempt_count"] == "3"


@pytest.mark.asyncio
async def test_xautoclaim_returns_abandoned_messages(monkeypatch):
    monkeypatch.setattr(settings, "STREAM_CLAIM_IDLE_MS", 1_000)
    adapter = RedisBusAdapter()
    adapter.redis = SimpleNamespace(
        xautoclaim=AsyncMock(return_value=["0-0", [("1-0", {"data": "{}"})], []])
    )

    messages = await adapter.claim_abandoned(
        "stream:test", "group:test", "consumer:test"
    )

    assert messages == [("1-0", {"data": "{}"})]
    adapter.redis.xautoclaim.assert_awaited_once_with(
        "stream:test",
        "group:test",
        "consumer:test",
        min_idle_time=1_000,
        start_id="0-0",
        count=10,
    )
