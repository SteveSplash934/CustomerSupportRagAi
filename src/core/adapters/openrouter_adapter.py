import logging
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
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.inference_model,
            "messages": messages,
            "temperature": 0.2,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"

        async with httpx.AsyncClient(timeout=45.0) as client:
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
