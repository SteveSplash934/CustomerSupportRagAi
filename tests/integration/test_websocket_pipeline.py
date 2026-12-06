import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from src.agent.worker import AgentWorker
from src.gateway.dependencies import get_redis_bus
from src.gateway.main import app


class _FakePubSub:
    def __init__(self) -> None:
        self.messages: asyncio.Queue[dict[str, str]] = asyncio.Queue()

    async def subscribe(self, channel: str) -> None:
        self.channel = channel

    async def listen(self):
        while True:
            yield await self.messages.get()

    async def unsubscribe(self, channel: str) -> None:
        return None

    async def aclose(self) -> None:
        return None


class _FakeRedis:
    def __init__(self) -> None:
        self.pubsub_client = _FakePubSub()

    def pubsub(self) -> _FakePubSub:
        return self.pubsub_client


class _FakeRedisBus:
    def __init__(self) -> None:
        self.redis = _FakeRedis()
        self.events: list[tuple[str, dict[str, str]]] = []

    async def publish_event(self, stream: str, payload: dict[str, str]) -> str:
        self.events.append((stream, payload))
        await self.redis.pubsub_client.messages.put(
            {
                "type": "message",
                "data": json.dumps(
                    {"event": "message_delta", "content": "Automated pipeline reply"}
                ),
            }
        )
        return "1-0"


def test_websocket_forwards_status_and_agent_pubsub_response():
    redis_bus = _FakeRedisBus()
    app.dependency_overrides[get_redis_bus] = lambda: redis_bus
    try:
        with (
            patch(
                "src.gateway.routers.chat.AgentRepository.get_or_create_session",
                new=AsyncMock(return_value=SimpleNamespace()),
            ),
            TestClient(app) as client,
            client.websocket_connect(f"/ws/v1/chat/{uuid.uuid4()}") as socket,
        ):
            socket.send_json({"user_prompt": "What is the return policy?"})
            responses = [socket.receive_json(), socket.receive_json()]

        assert {response["event"] for response in responses} == {
            "status",
            "message_delta",
        }
        assert redis_bus.events[0][1]["user_prompt"] == "What is the return policy?"
        assert uuid.UUID(redis_bus.events[0][1]["session_id"])
        assert uuid.UUID(redis_bus.events[0][1]["trace_id"])
    finally:
        app.dependency_overrides.clear()


def test_websocket_rejects_invalid_json_without_disconnect():
    redis_bus = _FakeRedisBus()
    app.dependency_overrides[get_redis_bus] = lambda: redis_bus
    try:
        with (
            patch(
                "src.gateway.routers.chat.AgentRepository.get_or_create_session",
                new=AsyncMock(return_value=SimpleNamespace()),
            ),
            TestClient(app) as client,
            client.websocket_connect(f"/ws/v1/chat/{uuid.uuid4()}") as socket,
        ):
            socket.send_text("")
            error = socket.receive_json()

        assert error["event"] == "error"
        assert error["code"] == "INVALID_MESSAGE"
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_agent_publishes_terminal_error_when_embedding_fails():
    worker = AgentWorker()
    worker.redis_bus.redis = SimpleNamespace(
        publish=AsyncMock(return_value=1),
        xack=AsyncMock(return_value=1),
        xadd=AsyncMock(return_value="2-0"),
    )
    worker.openrouter_adapter.generate_embedding = AsyncMock(
        side_effect=RuntimeError("embedding provider unavailable")
    )
    repository = SimpleNamespace(append_message=AsyncMock())

    @asynccontextmanager
    async def fake_session_context():
        yield SimpleNamespace()

    event = {
        "data": json.dumps(
            {
                "session_id": "failed-agent-session",
                "user_prompt": "Help me",
                "trace_id": str(uuid.uuid4()),
                "attempt_count": 2,
            }
        )
    }
    with (
        patch(
            "src.agent.worker.AsyncSessionLocal", return_value=fake_session_context()
        ),
        patch("src.agent.worker.AgentRepository", return_value=repository),
    ):
        await worker.process_prompt("1-0", event)

    published = worker.redis_bus.redis.publish.await_args.args
    assert published[0] == "channel:response:failed-agent-session"
    payload = json.loads(published[1])
    assert payload["event"] == "error"
    assert payload["code"] == "AGENT_PROCESSING_FAILED"
    assert payload["attempt_count"] == 3
    dead_letter = worker.redis_bus.redis.xadd.await_args.args
    assert dead_letter[0] == "stream:agent:dlq"
