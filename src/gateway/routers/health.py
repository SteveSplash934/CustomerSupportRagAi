import asyncio
from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as aioredis

from src.core.config import settings
from src.core.database import get_db_session
from src.core.adapters.minio_adapter import MinIOAdapter
from src.core.schemas.envelope import SuccessEnvelope

router = APIRouter(prefix="/api/v1", tags=["System Health"])


@router.get("/health", response_model=SuccessEnvelope)
async def check_system_health(
    db: AsyncSession = Depends(get_db_session),
) -> JSONResponse:
    """Comprehensive health check checking PostgreSQL, Redis, MinIO, and OpenRouter reachability."""
    health_status = {
        "database": "unhealthy",
        "redis": "unhealthy",
        "minio": "unhealthy",
        "openrouter_api": "unhealthy",
    }
    all_healthy = True

    # 1. Check PostgreSQL + pgvector
    try:
        result = await db.execute(text("SELECT 1;"))
        if result.scalar() == 1:
            health_status["database"] = "healthy"
    except Exception:
        all_healthy = False

    # 2. Check Redis
    try:
        redis_client = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        if await redis_client.ping():
            health_status["redis"] = "healthy"
        await redis_client.aclose()  # Fix: use aclose() instead of close()
    except Exception:
        all_healthy = False

    # 3. Check MinIO Storage
    try:
        minio_adapter = MinIOAdapter()
        if await asyncio.to_thread(minio_adapter.ping):
            health_status["minio"] = "healthy"
        else:
            all_healthy = False
    except Exception:
        all_healthy = False

    # 4. Check OpenRouter API Reachability
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            res = await client.get("https://openrouter.ai/api/v1/models")
            if res.status_code == 200:
                health_status["openrouter_api"] = "healthy"
            else:
                all_healthy = False
    except Exception:
        all_healthy = False

    response_payload = {
        "success": all_healthy,
        "message": "System health check completed",
        "data": {
            "status": "healthy" if all_healthy else "degraded",
            "services": health_status,
        },
    }

    http_status_code = (
        status.HTTP_200_OK if all_healthy else status.HTTP_500_INTERNAL_SERVER_ERROR
    )
    return JSONResponse(status_code=http_status_code, content=response_payload)