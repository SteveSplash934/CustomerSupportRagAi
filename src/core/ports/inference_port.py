from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from typing import Any


class AbstractInferenceProvider(ABC):
    @abstractmethod
    async def generate_embedding(self, text: str) -> list[float]:
        """Generate a vector embedding matching the configured schema dimension."""

    @abstractmethod
    async def generate_completion(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        on_content_delta: Callable[[str], Awaitable[None]] | None = None,
    ) -> dict[str, Any]:
        """Generate a response and optionally publish content chunks as they arrive."""
