import json
from unittest.mock import AsyncMock

import pytest

from src.core.adapters.openrouter_adapter import OpenRouterAdapter


class _StreamingResponse:
    status_code = 200

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    def raise_for_status(self) -> None:
        return None

    async def aiter_lines(self):
        chunks = [
            {"choices": [{"delta": {"content": "Grounded "}}]},
            {"choices": [{"delta": {"content": "answer"}}]},
        ]
        for chunk in chunks:
            yield f"data: {json.dumps(chunk)}"
        yield "data: [DONE]"


class _StreamingClient:
    def stream(self, *args, **kwargs):
        return _StreamingResponse()


@pytest.mark.asyncio
async def test_openrouter_streaming_emits_chunks_and_rebuilds_message():
    adapter = OpenRouterAdapter()
    on_delta = AsyncMock()

    result = await adapter._stream_completion(
        _StreamingClient(),  # type: ignore[arg-type]
        {"model": "test", "stream": True},
        on_delta,
    )

    assert [call.args[0] for call in on_delta.await_args_list] == [
        "Grounded ",
        "answer",
    ]
    assert result["choices"][0]["message"]["content"] == "Grounded answer"


def test_openrouter_streaming_reassembles_tool_call_deltas():
    accumulated: dict = {}

    OpenRouterAdapter._merge_tool_call_deltas(
        accumulated,
        [
            {
                "index": 0,
                "id": "call_",
                "type": "function",
                "function": {"name": "escalate_", "arguments": '{"rea'},
            }
        ],
    )
    OpenRouterAdapter._merge_tool_call_deltas(
        accumulated,
        [
            {
                "index": 0,
                "id": "1",
                "function": {"name": "to_human", "arguments": 'son":"help"}'},
            }
        ],
    )

    assert accumulated[0] == {
        "id": "call_1",
        "type": "function",
        "function": {
            "name": "escalate_to_human",
            "arguments": '{"reason":"help"}',
        },
    }
