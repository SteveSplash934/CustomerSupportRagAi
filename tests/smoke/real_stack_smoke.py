"""Opt-in smoke test for the running HTTPS/WSS stack.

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


async def main() -> None:
    async with httpx.AsyncClient(verify=VERIFY_TLS, timeout=20) as client:
        health = await client.get(f"{BASE_URL}/api/v1/health")
        health.raise_for_status()
        session = await client.post(f"{BASE_URL}/api/v1/chat/sessions")
        session.raise_for_status()
        session_id = session.json()["data"]["session_id"]
        uuid.UUID(session_id)

        upload = await client.post(
            f"{BASE_URL}/api/v1/files/upload",
            files={
                "file": ("smoke-test.txt", b"Smoke test support policy.", "text/plain")
            },
        )
        upload.raise_for_status()
        task_id = upload.json()["data"]["task_id"]
        ingestion = None
        for _ in range(30):
            status_response = await client.get(
                f"{BASE_URL}/api/v1/files/status/{task_id}"
            )
            status_response.raise_for_status()
            ingestion = status_response.json()["data"]
            if ingestion.get("status") in {"Indexed", "Failed"}:
                break
            await asyncio.sleep(1)
        assert ingestion and ingestion["status"] == "Indexed", ingestion

    tls = ssl.create_default_context()
    if not VERIFY_TLS:
        tls.check_hostname = False
        tls.verify_mode = ssl.CERT_NONE

    async with websockets.connect(
        f"{WS_URL}/ws/v1/chat/{session_id}", ssl=tls
    ) as socket:
        await socket.send(json.dumps({"user_prompt": "Who are you? Reply briefly."}))
        status_event = json.loads(await asyncio.wait_for(socket.recv(), timeout=20))
        terminal_event = json.loads(await asyncio.wait_for(socket.recv(), timeout=90))

    assert status_event["event"] == "status", status_event
    assert terminal_event["event"] in {
        "message_delta",
        "system_action",
        "error",
    }, terminal_event
    assert status_event["trace_id"] == terminal_event.get("trace_id"), (
        status_event,
        terminal_event,
    )
    print(
        json.dumps(
            {
                "session_id": session_id,
                "ingestion": ingestion,
                "status": status_event,
                "terminal": terminal_event,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
