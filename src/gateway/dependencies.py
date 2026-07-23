from src.core.adapters.minio_adapter import MinIOAdapter
from src.core.adapters.redis_bus_adapter import RedisBusAdapter

_redis_bus_instance: RedisBusAdapter | None = None
_minio_adapter_instance: MinIOAdapter | None = None


async def get_redis_bus() -> RedisBusAdapter:
    global _redis_bus_instance
    if not _redis_bus_instance:
        _redis_bus_instance = RedisBusAdapter()
        await _redis_bus_instance.connect()
    return _redis_bus_instance


def get_minio_adapter() -> MinIOAdapter:
    global _minio_adapter_instance
    if not _minio_adapter_instance:
        _minio_adapter_instance = MinIOAdapter()
    return _minio_adapter_instance