import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from src.core.config import settings
from src.core.ports.inference_port import AbstractInferenceProvider

logger = logging.getLogger(__name__)


class OpenRouterAdapter(AbstractInferenceProvider):
    """Production Adapter calling OpenRouter REST API for LLM & Embeddings."""

    def __init__(self) -> None:
        self.api_key = settings.OPENROUTER_API_KEY
        self.inference_model = settings.INFERENCE_MODEL
        self.embedding_model = settings.EMBEDDING_MODEL
        self.base_url = "https://openrouter.ai/api/v1"
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": "https://customersupportrag.ai",
            "X-Title": "Customer Support RAG AI",
            "Content-Type": "application/json",
        }

    async def generate_embedding(self, text: str) -> list[float]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self.base_url}/embeddings",
                headers=self.headers,
                json={
                    "model": self.embedding_model,
                    "input": text,
                },
            )
            if response.status_code != 200:
                logger.error(
                    f"OpenRouter Embeddings Error ({response.status_code}): {response.text}"
                )
            response.raise_for_status()
            data = response.json()
            embedding = data["data"][0]["embedding"]
            if len(embedding) != settings.VECTOR_DIMENSION:
                raise ValueError(
                    "Embedding dimension mismatch: "
                    f"model '{self.embedding_model}' returned {len(embedding)}, "
                    f"expected {settings.VECTOR_DIMENSION}"
                )
            return embedding

    async def generate_completion(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        on_content_delta: Callable[[str], Awaitable[None]] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.inference_model,
            "messages": messages,
            "temperature": 0.2,
            "stream": on_content_delta is not None,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        async with httpx.AsyncClient(timeout=45.0) as client:
            if on_content_delta is not None:
                return await self._stream_completion(client, payload, on_content_delta)
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self.headers,
                json=payload,
            )
            if response.status_code != 200:
                logger.error(
                    f"OpenRouter LLM Error ({response.status_code}): {response.text}"
                )
            response.raise_for_status()
            return response.json()

    async def _stream_completion(
        self,
        client: httpx.AsyncClient,
        payload: dict[str, Any],
        on_content_delta: Callable[[str], Awaitable[None]],
    ) -> dict[str, Any]:
        content_parts: list[str] = []
        tool_calls: dict[int, dict[str, Any]] = {}

        async with client.stream(
            "POST",
            f"{self.base_url}/chat/completions",
            headers=self.headers,
            json=payload,
        ) as response:
            if response.status_code != 200:
                body = await response.aread()
                logger.error(
                    "OpenRouter streaming error (%s): %s",
                    response.status_code,
                    body.decode(errors="replace"),
                )
            response.raise_for_status()

            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line.removeprefix("data:").strip()
                if not data or data == "[DONE]":
                    continue
                chunk = json.loads(data)
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                delta = choices[0].get("delta") or {}
                content = delta.get("content")
                if content:
                    content_parts.append(content)
                    await on_content_delta(content)
                self._merge_tool_call_deltas(tool_calls, delta.get("tool_calls") or [])

        message: dict[str, Any] = {
            "role": "assistant",
            "content": "".join(content_parts),
        }
        if tool_calls:
            message["tool_calls"] = [tool_calls[index] for index in sorted(tool_calls)]
        return {"choices": [{"message": message}]}

    @staticmethod
    def _merge_tool_call_deltas(
        accumulated: dict[int, dict[str, Any]], deltas: list[dict[str, Any]]
    ) -> None:
        for delta in deltas:
            index = int(delta.get("index", 0))
            target = accumulated.setdefault(
                index,
                {
                    "id": "",
                    "type": "function",
                    "function": {"name": "", "arguments": ""},
                },
            )
            if delta.get("id"):
                target["id"] += delta["id"]
            if delta.get("type"):
                target["type"] = delta["type"]
            function = delta.get("function") or {}
            if function.get("name"):
                target["function"]["name"] += function["name"]
            if function.get("arguments"):
                target["function"]["arguments"] += function["arguments"]
