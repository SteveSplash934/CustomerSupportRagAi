"""Opt-in smoke test for the running HTTPS/SSE/WSS stack.

Run: uv run python tests/smoke/real_stack_smoke.py
Set VERIFY_TLS=true when the localhost certificate is trusted.
"""

import asyncio
import json
import os
import ssl
import uuid

import httpx
import websockets

BASE_URL = os.getenv("SMOKE_BASE_URL", "https://localhost:18100")
WS_URL = os.getenv("SMOKE_WS_URL", "wss://localhost:18100")
VERIFY_TLS = os.getenv("VERIFY_TLS", "false").lower() == "true"
ALLOW_PROVIDER_RATE_LIMIT = (
    os.getenv("SMOKE_ALLOW_PROVIDER_RATE_LIMIT", "false").lower() == "true"
)
SKIP_GITHUB = os.getenv("SMOKE_SKIP_GITHUB", "false").lower() == "true"
GITHUB_REPOSITORY = os.getenv("SMOKE_GITHUB_REPOSITORY", "octocat/Spoon-Knife")
GITHUB_REF = os.getenv("SMOKE_GITHUB_REF", "main")


async def wait_for_ingestion(
    client: httpx.AsyncClient, task_id: str, *, attempts: int = 90
) -> dict:
    ingestion = None
    for _ in range(attempts):
        response = await client.get(f"{BASE_URL}/api/v1/files/status/{task_id}")
        response.raise_for_status()
        ingestion = response.json()["data"]
        if ingestion.get("status") in {"Indexed", "Failed"}:
            return ingestion
        await asyncio.sleep(1)
    raise AssertionError(f"Ingestion task {task_id} timed out: {ingestion}")


def assert_ingestion_terminal(ingestion: dict) -> None:
    """Require indexing unless degraded-provider testing is explicitly enabled."""
    if ingestion["status"] == "Indexed":
        return
    assert ALLOW_PROVIDER_RATE_LIMIT, ingestion
    assert ingestion["status"] == "Failed", ingestion
    assert ingestion["attempt_count"] == 3, ingestion
    assert ingestion["error_type"] == "HTTPStatusError", ingestion
    assert "429 Too Many Requests" in ingestion["error_message"], ingestion


def assert_agent_terminal(event: dict) -> None:
    if event["event"] in {"message_delta", "message_completed", "system_action"}:
        return
    assert ALLOW_PROVIDER_RATE_LIMIT, event
    assert event["event"] == "error", event
    assert event["code"] == "AGENT_PROCESSING_FAILED", event
    assert event["attempt_count"] == 3, event


async def create_session(client: httpx.AsyncClient) -> str:
    response = await client.post(f"{BASE_URL}/api/v1/chat/sessions")
    response.raise_for_status()
    session_id = response.json()["data"]["session_id"]
    uuid.UUID(session_id)
    return session_id


async def collect_sse(client: httpx.AsyncClient, session_id: str) -> list[dict]:
    events: list[dict] = []
    async with client.stream(
        "POST",
        f"{BASE_URL}/api/v1/chat/completions",
        json={
            "session_id": session_id,
            "user_prompt": "What support policy was added by the smoke test? Reply briefly.",
            "stream": True,
        },
    ) as response:
        response.raise_for_status()
        assert response.headers["content-type"].startswith("text/event-stream")
        async for line in response.aiter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line.removeprefix("data: ")))
    return events


async def main() -> None:
    timeout = httpx.Timeout(120.0, connect=20.0)
    async with httpx.AsyncClient(verify=VERIFY_TLS, timeout=timeout) as client:
        health = await client.get(f"{BASE_URL}/api/v1/health")
        health.raise_for_status()

        upload = await client.post(
            f"{BASE_URL}/api/v1/files/upload",
            files={
                "file": (
                    "smoke-test.txt",
                    b"Smoke test support policy: damaged items may be returned within 14 days.",
                    "text/plain",
                )
            },
        )
        upload.raise_for_status()
        upload_ingestion = await wait_for_ingestion(
            client, upload.json()["data"]["task_id"]
        )
        assert_ingestion_terminal(upload_ingestion)

        github_data = None
        github_ingestions = []
        if not SKIP_GITHUB:
            github_sync = await client.post(
                f"{BASE_URL}/api/v1/github/sync",
                json={"repository": GITHUB_REPOSITORY, "ref": GITHUB_REF},
            )
            github_sync.raise_for_status()
            github_data = github_sync.json()["data"]
            assert github_data["discovered_files"] > 0, github_data
            for task in github_data["queued_tasks"]:
                result = await wait_for_ingestion(client, task["task_id"])
                github_ingestions.append(result)
            for item in github_ingestions:
                assert_ingestion_terminal(item)

        json_session_id = await create_session(client)
        completion = await client.post(
            f"{BASE_URL}/api/v1/chat/completions",
            json={
                "session_id": json_session_id,
                "user_prompt": "What is the smoke test return window? Reply briefly.",
                "stream": False,
            },
        )
        completion.raise_for_status()
        completion_data = completion.json()["data"]
        assert_agent_terminal(completion_data)
        uuid.UUID(completion_data["trace_id"])

        sse_session_id = await create_session(client)
        sse_events = await collect_sse(client, sse_session_id)
        assert len(sse_events) >= 2, sse_events
        assert sse_events[0]["event"] == "status", sse_events
        assert_agent_terminal(sse_events[-1])
        assert sse_events[0]["trace_id"] == sse_events[-1].get("trace_id"), sse_events

        websocket_session_id = await create_session(client)

    tls = ssl.create_default_context()
    if not VERIFY_TLS:
        tls.check_hostname = False
        tls.verify_mode = ssl.CERT_NONE

    async with websockets.connect(
        f"{WS_URL}/ws/v1/chat/{websocket_session_id}", ssl=tls
    ) as socket:
        await socket.send(
            json.dumps(
                {"user_prompt": "What is the smoke test return window? Reply briefly."}
            )
        )
        status_event = json.loads(await asyncio.wait_for(socket.recv(), timeout=20))
        websocket_events = []
        while True:
            event = json.loads(await asyncio.wait_for(socket.recv(), timeout=90))
            websocket_events.append(event)
            if event["event"] in {"message_completed", "system_action", "error"}:
                break
        terminal_event = websocket_events[-1]

    assert status_event["event"] == "status", status_event
    assert_agent_terminal(terminal_event)
    if terminal_event["event"] == "message_completed":
        assert any(event["event"] == "message_delta" for event in websocket_events)
    assert status_event["trace_id"] == terminal_event.get("trace_id"), (
        status_event,
        terminal_event,
    )
    print(
        json.dumps(
            {
                "upload_ingestion": upload_ingestion,
                "github_sync": github_data,
                "github_ingestions": github_ingestions,
                "https_json_completion": completion_data,
                "https_sse_events": sse_events,
                "wss_session_id": websocket_session_id,
                "wss_status": status_event,
                "wss_events": websocket_events,
                "wss_terminal": terminal_event,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
