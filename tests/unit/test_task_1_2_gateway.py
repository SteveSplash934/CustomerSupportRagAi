import json
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from src.core.database import get_db_session
from src.gateway.dependencies import get_redis_bus
from src.gateway.main import app
from src.ingestion.worker import IngestionWorker


class _FakeDatabase:
    def __init__(self) -> None:
        self.added: list[object] = []

    def add(self, value: object) -> None:
        self.added.append(value)

    async def commit(self) -> None:
        return None


class _FakeSessionListResult:
    def __init__(self, rows: list[tuple]) -> None:
        self.rows = rows

    def all(self) -> list[tuple]:
        return self.rows


class _FakeGitHubClient:
    def __init__(self, payload: dict, status_code: int = 200) -> None:
        self.payload = payload
        self.status_code = status_code

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    async def get(self, url: str, **kwargs) -> httpx.Response:
        request = httpx.Request("GET", url)
        return httpx.Response(self.status_code, request=request, json=self.payload)


class _FakePubSub:
    def __init__(self) -> None:
        self.messages: list[dict] = []
        self.unsubscribed = False
        self.closed = False

    async def subscribe(self, channel: str) -> None:
        self.channel = channel

    async def listen(self):
        for message in self.messages:
            yield message

    async def unsubscribe(self, channel: str) -> None:
        self.unsubscribed = True

    async def aclose(self) -> None:
        self.closed = True


class _FakeRedisBus:
    def __init__(self, *, completion: bool = False) -> None:
        self.events: list[tuple[str, dict]] = []
        self.pubsub = _FakePubSub()
        self.redis = SimpleNamespace(pubsub=lambda: self.pubsub)
        self.completion = completion

    async def publish_event(self, stream: str, payload: dict) -> str:
        self.events.append((stream, payload))
        if self.completion:
            self.pubsub.messages.append(
                {
                    "type": "message",
                    "data": json.dumps(
                        {
                            "event": "message_delta",
                            "content": "Grounded answer",
                            "trace_id": payload["trace_id"],
                        }
                    ),
                }
            )
            self.pubsub.messages.append(
                {
                    "type": "message",
                    "data": json.dumps(
                        {
                            "event": "message_completed",
                            "trace_id": payload["trace_id"],
                        }
                    ),
                }
            )
        return "1-0"


class _FailingRedisBus(_FakeRedisBus):
    def __init__(self, fail_after: int) -> None:
        super().__init__()
        self.fail_after = fail_after

    async def publish_event(self, stream: str, payload: dict) -> str:
        if len(self.events) >= self.fail_after:
            raise ConnectionError("Redis unavailable")
        return await super().publish_event(stream, payload)


@pytest.mark.asyncio
async def test_github_sync_queues_supported_repository_files():
    database = _FakeDatabase()
    redis_bus = _FakeRedisBus()
    tree = {
        "truncated": False,
        "tree": [
            {"path": "docs/guide.md", "type": "blob"},
            {"path": "policies/refunds.pdf", "type": "blob"},
            {"path": "src/main.py", "type": "blob"},
            {"path": "docs", "type": "tree"},
        ],
    }
    app.dependency_overrides[get_db_session] = lambda: database
    app.dependency_overrides[get_redis_bus] = lambda: redis_bus
    try:
        with patch(
            "src.gateway.routers.github.httpx.AsyncClient",
            return_value=_FakeGitHubClient(tree),
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/api/v1/github/sync",
                    json={"repository": "owner/project", "ref": "main"},
                )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 202
    data = response.json()["data"]
    assert data["discovered_files"] == 2
    assert {event[1]["file_path"] for event in redis_bus.events} == {
        "docs/guide.md",
        "policies/refunds.pdf",
    }
    assert all(event[1]["source_type"] == "github_sync" for event in redis_bus.events)
    assert len(database.added) == 2


@pytest.mark.asyncio
async def test_github_sync_marks_unpublished_tasks_failed():
    database = _FakeDatabase()
    redis_bus = _FailingRedisBus(fail_after=1)
    tree = {
        "truncated": False,
        "tree": [
            {"path": "docs/first.md", "type": "blob"},
            {"path": "docs/second.md", "type": "blob"},
        ],
    }
    app.dependency_overrides[get_db_session] = lambda: database
    app.dependency_overrides[get_redis_bus] = lambda: redis_bus
    try:
        with patch(
            "src.gateway.routers.github.httpx.AsyncClient",
            return_value=_FakeGitHubClient(tree),
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/api/v1/github/sync",
                    json={"repository": "owner/project", "ref": "main"},
                )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert database.added[0].status.value == "Queued"
    assert database.added[1].status.value == "Failed"
    assert database.added[1].error_type == "RedisPublishError"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("github_payload", "github_status", "expected_status"),
    [
        ({"message": "Not Found"}, 404, 404),
        ({"truncated": True, "tree": []}, 200, 422),
    ],
)
async def test_github_sync_rejects_missing_or_truncated_trees(
    github_payload: dict, github_status: int, expected_status: int
):
    database = _FakeDatabase()
    redis_bus = _FakeRedisBus()
    app.dependency_overrides[get_db_session] = lambda: database
    app.dependency_overrides[get_redis_bus] = lambda: redis_bus
    try:
        with patch(
            "src.gateway.routers.github.httpx.AsyncClient",
            return_value=_FakeGitHubClient(github_payload, github_status),
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/api/v1/github/sync",
                    json={"repository": "owner/project", "ref": "main"},
                )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == expected_status
    assert database.added == []
    assert redis_bus.events == []


@pytest.mark.asyncio
async def test_chat_completion_returns_json_agent_response():
    redis_bus = _FakeRedisBus(completion=True)
    session_id = str(uuid.uuid4())
    app.dependency_overrides[get_db_session] = lambda: SimpleNamespace()
    app.dependency_overrides[get_redis_bus] = lambda: redis_bus
    try:
        with patch(
            "src.gateway.routers.chat.AgentRepository.get_or_create_session",
            new=AsyncMock(return_value=SimpleNamespace(session_id=session_id)),
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/api/v1/chat/completions",
                    json={"session_id": session_id, "user_prompt": "Help me"},
                )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["event"] == "message_delta"
    assert data["content"] == "Grounded answer"
    assert data["session_id"] == session_id
    assert redis_bus.events[0][1]["user_prompt"] == "Help me"


@pytest.mark.asyncio
async def test_chat_completion_rejects_blank_prompt():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/api/v1/chat/completions",
            json={"user_prompt": "   "},
        )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_list_chat_sessions_returns_recent_conversation_summaries():
    from datetime import UTC, datetime

    timestamp = datetime.now(UTC)
    session = SimpleNamespace(
        session_id=str(uuid.uuid4()),
        status=SimpleNamespace(value="ai_managed"),
        created_at=timestamp,
        updated_at=timestamp,
    )
    database = SimpleNamespace(
        execute=AsyncMock(
            return_value=_FakeSessionListResult(
                [(session, 3, "Latest customer question", timestamp)]
            )
        )
    )
    app.dependency_overrides[get_db_session] = lambda: database
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/chat/sessions")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    summary = response.json()["data"]["sessions"][0]
    assert summary["session_id"] == session.session_id
    assert summary["message_count"] == 3
    assert summary["last_message"] == "Latest customer question"


@pytest.mark.asyncio
async def test_list_chat_sessions_does_not_return_empty_conversations():
    database = SimpleNamespace(
        execute=AsyncMock(return_value=_FakeSessionListResult([]))
    )
    app.dependency_overrides[get_db_session] = lambda: database
    try:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/api/v1/chat/sessions")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["data"]["sessions"] == []


@pytest.mark.asyncio
async def test_chat_completion_streams_sse_events():
    redis_bus = _FakeRedisBus(completion=True)
    session_id = str(uuid.uuid4())
    app.dependency_overrides[get_db_session] = lambda: SimpleNamespace()
    app.dependency_overrides[get_redis_bus] = lambda: redis_bus
    try:
        with patch(
            "src.gateway.routers.chat.AgentRepository.get_or_create_session",
            new=AsyncMock(return_value=SimpleNamespace(session_id=session_id)),
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                response = await client.post(
                    "/api/v1/chat/completions",
                    json={"user_prompt": "Help me", "stream": True},
                )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "event: status" in response.text
    assert "event: message_delta" in response.text
    assert "Grounded answer" in response.text


@pytest.mark.asyncio
async def test_dispatch_ignores_unrelated_events_and_cleans_up():
    from src.gateway.routers.chat import _dispatch_agent_prompt

    redis_bus = _FakeRedisBus()
    trace_id = str(uuid.uuid4())
    redis_bus.pubsub.messages = [
        {
            "type": "message",
            "data": json.dumps(
                {
                    "event": "message_delta",
                    "content": "Wrong response",
                    "trace_id": str(uuid.uuid4()),
                }
            ),
        },
        {
            "type": "message",
            "data": json.dumps(
                {
                    "event": "message_delta",
                    "content": "Correct response",
                    "trace_id": trace_id,
                }
            ),
        },
        {
            "type": "message",
            "data": json.dumps(
                {
                    "event": "message_completed",
                    "trace_id": trace_id,
                }
            ),
        },
    ]

    events = [
        event
        async for event in _dispatch_agent_prompt(
            redis_bus, str(uuid.uuid4()), "Help me", trace_id
        )
    ]

    assert [event["event"] for event in events] == [
        "status",
        "message_delta",
        "message_completed",
    ]
    assert events[-2]["content"] == "Correct response"
    assert redis_bus.pubsub.unsubscribed is True
    assert redis_bus.pubsub.closed is True


@pytest.mark.asyncio
async def test_github_sync_worker_fetches_and_ingests_one_file():
    worker = IngestionWorker()
    worker._ingest_markdown_content = AsyncMock()

    class _RawGitHubClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def get(self, url: str, **kwargs) -> httpx.Response:
            request = httpx.Request("GET", url)
            return httpx.Response(200, request=request, content=b"# Return policy")

    with patch(
        "src.ingestion.worker.httpx.AsyncClient", return_value=_RawGitHubClient()
    ):
        await worker._process_github_sync(
            {
                "repository_name": "owner/project",
                "file_path": "docs/policy.md",
                "ref": "main",
            }
        )

    worker._ingest_markdown_content.assert_awaited_once_with(
        "owner/project", "docs/policy.md", "# Return policy"
    )
