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
    """Receives HMAC-validated GitHub push events and dispatches GitOps ingestion task."""
    payload = json.loads(body_bytes.decode("utf-8")) if body_bytes else {}
    trace_id = getattr(request.state, "trace_id", str(uuid.uuid4()))

    repository_name = payload.get("repository", {}).get("full_name")
    ref = payload.get("ref")
    head_commit = payload.get("head_commit") or {}
    commit_sha = payload.get("after") or head_commit.get("id")
    commits = payload.get("commits", [])

    task_id = str(uuid.uuid4())
    ingestion_payload = {
        "task_id": task_id,
        "source_type": "github_webhook",
        "repository_name": repository_name,
        "ref": ref,
        "commit_sha": commit_sha,
        "commits": commits,
        "trace_id": trace_id,
    }

    await redis_bus.publish_event(STREAM_INGESTION, ingestion_payload)

    return SuccessEnvelope(
        message="GitHub webhook event received and queued for ingestion",
        data={
            "task_id": task_id,
            "status": "Queued",
            "repository": repository_name,
            "commit_sha": commit_sha,
            "trace_id": trace_id,
        },
    )