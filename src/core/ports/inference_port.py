from abc import ABC, abstractmethod
from typing import Any


class AbstractInferenceProvider(ABC):
    @abstractmethod
    async def generate_embedding(self, text: str) -> list[float]:
        """Generates a 1024-dimensional vector embedding for text using Nemotron."""
        pass

    @abstractmethod
    async def generate_completion(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Generates LLM response with optional native tool-calling execution."""
        pass