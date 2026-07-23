import json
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
            self.redis = aioredis.from_url(
                self.redis_url, decode_responses=True
            )

    async def close(self) -> None:
        if self.redis:
            await self.redis.close()
            self.redis = None

    async def publish_event(self, stream_name: str, payload: dict[str, Any]) -> str:
        if not self.redis:
            await self.connect()
        
        # Serialize nested dictionaries into JSON string for Redis Stream entry
        fields = {"data": json.dumps(payload)}
        msg_id = await self.redis.xadd(stream_name, fields) # type: ignore
        return str(msg_id)

    async def ensure_consumer_group(self, stream_name: str, group_name: str) -> None:
        if not self.redis:
            await self.connect()
        try:
            await self.redis.xgroup_create( # type: ignore
                stream_name, group_name, id="0", mkstream=True
            )
        except aioredis.ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise