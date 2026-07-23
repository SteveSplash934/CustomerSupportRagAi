import json
import uuid
from fastapi import APIRouter, Depends, Request, status
from src.core.constants import STREAM_INGESTION
from src.core.schemas.envelope import SuccessEnvelope
from src.gateway.dependencies import get_redis_bus
from src.gateway.middlewares.hmac_auth import verify_github_hmac_signature

router = APIRouter(prefix="/api/v1/webhooks", tags=["GitOps Webhooks"])


@router.post("/github", status_code=status.HTTP_202_ACCEPTED, response_model=SuccessEnvelope)
async def github_webhook_event(
    request: Request,
    body_bytes: bytes = Depends(verify_github_hmac_signature),
    redis_bus=Depends(get_redis_bus),
) -> SuccessEnvelope:
    """Receives HMAC-validated GitHub push events and dispatches to stream:ingestion."""
    payload = json.loads(body_bytes.decode("utf-8")) if body_bytes else {}
    trace_id = getattr(request.state, "trace_id", str(uuid.uuid4()))

    repository_name = payload.get("repository", {}).get("full_name", "github_repo")
    commits = payload.get("commits", [])

    task_id = str(uuid.uuid4())
    ingestion_payload = {
        "task_id": task_id,
        "source_type": "github_webhook",
        "repository_name": repository_name,
        "file_path": "repository_push",
        "action": "upsert",
        "commits": commits,
        "trace_id": trace_id,
    }

    await redis_bus.publish_event(STREAM_INGESTION, ingestion_payload)

    return SuccessEnvelope(
        message="GitHub webhook event queued for ingestion",
        data={"task_id": task_id, "status": "Queued", "trace_id": trace_id},
    )