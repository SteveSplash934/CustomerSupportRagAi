import asyncio
import logging
import time
from enum import Enum
from typing import Any, Callable, Coroutine
from src.core.constants import (
    CIRCUIT_BREAKER_FAILURE_THRESHOLD,
    CIRCUIT_BREAKER_WINDOW_SECONDS,
)

logger = logging.getLogger("circuit_breaker")


class CircuitState(str, Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class CircuitBreakerOpenException(Exception):
    """Raised when the circuit breaker is in OPEN state."""

    pass


class DistributedCircuitBreaker:
    """Distributed Circuit Breaker wrapping external LLM & DB calls."""

    def __init__(
        self,
        failure_threshold: int = CIRCUIT_BREAKER_FAILURE_THRESHOLD,
        recovery_time: float = CIRCUIT_BREAKER_WINDOW_SECONDS,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.recovery_time = recovery_time
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_state_change = time.time()

    async def call(
        self, func: Callable[..., Coroutine[Any, Any, Any]], *args: Any, **kwargs: Any
    ) -> Any:
        current_time = time.time()

        # Check if circuit should transition from OPEN to HALF_OPEN
        if self.state == CircuitState.OPEN:
            if current_time - self.last_state_change >= self.recovery_time:
                logger.info(
                    "Circuit Breaker recovery time elapsed. Transitioning to HALF_OPEN state."
                )
                self.state = CircuitState.HALF_OPEN
                self.last_state_change = current_time
            else:
                logger.warning(
                    "Circuit Breaker is OPEN. Short-circuiting external LLM request."
                )
                raise CircuitBreakerOpenException(
                    "Circuit breaker is OPEN due to external LLM failures/timeouts."
                )

        try:
            result = await func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise e

    def _on_success(self) -> None:
        if self.state == CircuitState.HALF_OPEN:
            logger.info("External service call succeeded in HALF_OPEN state. Resetting to CLOSED.")
            self.state = CircuitState.CLOSED
            self.failure_count = 0
            self.last_state_change = time.time()

    def _on_failure(self) -> None:
        self.failure_count += 1
        logger.warning(
            f"Circuit Breaker failure recorded ({self.failure_count}/{self.failure_threshold})"
        )
        if (
            self.failure_count >= self.failure_threshold
            or self.state == CircuitState.HALF_OPEN
        ):
            logger.error(
                f"Failure threshold reached. Tripping Circuit Breaker to OPEN state!"
            )
            self.state = CircuitState.OPEN
            self.last_state_change = time.time()