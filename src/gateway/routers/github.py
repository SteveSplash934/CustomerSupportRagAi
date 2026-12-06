import uuid
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import settings
from src.core.constants import STREAM_INGESTION, IngestionStatus
from src.core.database import get_db_session
from src.core.models.document import IngestionTask
from src.core.schemas.envelope import SuccessEnvelope
from src.core.schemas.github import GitHubSyncRequest
from src.gateway.dependencies import get_redis_bus
from src.ingestion.parser.extractors import DocumentExtractor

router = APIRouter(prefix="/api/v1/github", tags=["GitHub Repository Sync"])


def _github_headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "CustomerSupportRagAi-GitOps",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if settings.GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {settings.GITHUB_TOKEN}"
    return headers


@router.post(
    "/sync", status_code=status.HTTP_202_ACCEPTED, response_model=SuccessEnvelope
)
async def sync_github_repository(
    payload: GitHubSyncRequest,
    request: Request,
    redis_bus=Depends(get_redis_bus),  # noqa: B008
    db: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> SuccessEnvelope:
    """Discover supported files in a GitHub repository and queue each for ingestion."""
    trace_id = getattr(request.state, "trace_id", str(uuid.uuid4()))
    tree_url = (
        f"https://api.github.com/repos/{payload.repository}/git/trees/"
        f"{quote(payload.ref, safe='')}"
    )

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                tree_url,
                headers=_github_headers(),
                params={"recursive": "1"},
            )
            response.raise_for_status()
    except httpx.HTTPStatusError as error:
        upstream_status = error.response.status_code
        if upstream_status == status.HTTP_404_NOT_FOUND:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="GitHub repository or ref was not found",
            ) from error
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"GitHub API returned HTTP {upstream_status}",
        ) from error
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to reach the GitHub API",
        ) from error

    tree_payload = response.json()
    if tree_payload.get("truncated"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="GitHub truncated the recursive tree; sync a narrower ref or repository",
        )

    supported_paths = sorted(
        {
            item["path"]
            for item in tree_payload.get("tree", [])
            if item.get("type") == "blob"
            and isinstance(item.get("path"), str)
            and DocumentExtractor.is_supported(item["path"])
        }
    )

    queued_tasks: list[dict[str, str]] = []
    task_records: list[IngestionTask] = []
    for file_path in supported_paths:
        task_id = uuid.uuid4()
        record = IngestionTask(
            task_id=task_id,
            file_path=file_path,
            status=IngestionStatus.QUEUED,
        )
        db.add(record)
        task_records.append(record)
        queued_tasks.append({"task_id": str(task_id), "file_path": file_path})

    await db.commit()

    published_count = 0
    try:
        for task in queued_tasks:
            await redis_bus.publish_event(
                STREAM_INGESTION,
                {
                    **task,
                    "source_type": "github_sync",
                    "repository_name": payload.repository,
                    "ref": payload.ref,
                    "trace_id": trace_id,
                },
            )
            published_count += 1
    except Exception as error:
        for record in task_records[published_count:]:
            record.status = IngestionStatus.FAILED
            record.error_type = "RedisPublishError"
            record.error_message = str(error)
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "GitHub sync was only partially queued: "
                f"{published_count} of {len(queued_tasks)} tasks published"
            ),
        ) from error

    return SuccessEnvelope(
        message="GitHub repository sync queued",
        data={
            "repository": payload.repository,
            "ref": payload.ref,
            "discovered_files": len(supported_paths),
            "queued_tasks": queued_tasks,
            "trace_id": trace_id,
        },
    )
