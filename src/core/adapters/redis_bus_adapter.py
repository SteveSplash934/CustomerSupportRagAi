import json
from datetime import UTC, datetime
from typing import Any

import redis.asyncio as aioredis

from src.core.config import settings


class RedisBusAdapter:
    """Async Redis Streams Publisher and Consumer Group Bus."""

    def __init__(self) -> None:
        self.redis_url = settings.REDIS_URL
        self.redis: aioredis.Redis | None = None

    async def connect(self) -> None:
        if not self.redis:
            self.redis = aioredis.from_url(self.redis_url, decode_responses=True)

    async def close(self) -> None:
        if self.redis:
            await self.redis.aclose()
            self.redis = None

    async def publish_event(self, stream_name: str, payload: dict[str, Any]) -> str:
        if not self.redis:
            await self.connect()

        # Serialize nested dictionaries into JSON string for Redis Stream entry
        fields = {"data": json.dumps(payload)}
        msg_id = await self.redis.xadd(stream_name, fields)  # type: ignore
        return str(msg_id)

    async def ensure_consumer_group(self, stream_name: str, group_name: str) -> None:
        if not self.redis:
            await self.connect()
        try:
            await self.redis.xgroup_create(  # type: ignore
                stream_name, group_name, id="0", mkstream=True
            )
        except aioredis.ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise

    async def claim_abandoned(
        self,
        stream_name: str,
        group_name: str,
        consumer_name: str,
        *,
        count: int = 10,
    ) -> list[tuple[str, dict[str, str]]]:
        """Claim deliveries left pending by crashed or stalled consumers."""
        if not self.redis:
            await self.connect()
        result = await self.redis.xautoclaim(  # type: ignore
            stream_name,
            group_name,
            consumer_name,
            min_idle_time=settings.STREAM_CLAIM_IDLE_MS,
            start_id="0-0",
            count=count,
        )
        return list(result[1]) if len(result) > 1 else []

    async def retry_or_dead_letter(
        self,
        *,
        stream_name: str,
        group_name: str,
        dead_letter_stream: str,
        message_id: str,
        payload: dict[str, Any],
        error: Exception,
    ) -> tuple[bool, int]:
        """Republish a failed event with an attempt count or archive it in a DLQ."""
        if not self.redis:
            await self.connect()
        attempt_count = int(payload.get("attempt_count", 0)) + 1
        failed_payload = {**payload, "attempt_count": attempt_count}
        error_metadata = {
            "error_type": type(error).__name__,
            "error_message": str(error),
            "failed_at": datetime.now(UTC).isoformat(),
            "source_stream": stream_name,
            "original_message_id": message_id,
        }
        dead_lettered = attempt_count >= settings.STREAM_MAX_ATTEMPTS
        if dead_lettered:
            await self.redis.xadd(  # type: ignore
                dead_letter_stream,
                {
                    "data": json.dumps(failed_payload),
                    "error": json.dumps(error_metadata),
                    "attempt_count": str(attempt_count),
                },
            )
        else:
            failed_payload["last_error"] = error_metadata
            await self.publish_event(stream_name, failed_payload)
        await self.redis.xack(stream_name, group_name, message_id)  # type: ignore
        return dead_lettered, attempt_count
