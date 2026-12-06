import uuid

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.constants import STREAM_INGESTION, IngestionStatus
from src.core.database import get_db_session
from src.core.models.document import DocumentChunk, IngestionTask
from src.core.schemas.envelope import SuccessEnvelope
from src.gateway.dependencies import get_minio_adapter, get_redis_bus

router = APIRouter(prefix="/api/v1/files", tags=["File Management"])


@router.post(
    "/upload", status_code=status.HTTP_201_CREATED, response_model=SuccessEnvelope
)
async def upload_file(
    request: Request,
    file: UploadFile = File(...),  # noqa: B008
    minio_adapter=Depends(get_minio_adapter),  # noqa: B008
    redis_bus=Depends(get_redis_bus),  # noqa: B008
    db: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> SuccessEnvelope:
    """Uploads file to MinIO storage and queues processing task on stream:ingestion."""
    trace_id = getattr(request.state, "trace_id", str(uuid.uuid4()))
    file_bytes = await file.read()

    file_key = f"manual_uploads/{uuid.uuid4()}_{file.filename}"
    content_type = file.content_type or "text/plain"

    # Save raw file to MinIO
    await minio_adapter.upload_file(file_bytes, file_key, content_type)

    task_id = str(uuid.uuid4())
    task_payload = {
        "task_id": task_id,
        "source_type": "manual_upload",
        "repository_name": "manual_uploads",
        "file_path": file_key,
        "action": "upsert",
        "content_type": content_type,
        "trace_id": trace_id,
    }

    db.add(
        IngestionTask(
            task_id=uuid.UUID(task_id),
            file_path=file_key,
            status=IngestionStatus.QUEUED,
        )
    )
    await db.commit()

    await redis_bus.publish_event(STREAM_INGESTION, task_payload)

    return SuccessEnvelope(
        message="File uploaded successfully and ingestion task queued",
        data={"task_id": task_id, "file_key": file_key, "trace_id": trace_id},
    )


@router.get("/list", response_model=SuccessEnvelope)
async def list_files(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> SuccessEnvelope:
    """Lists indexed document chunks with pagination."""
    count_stmt = select(func.count(DocumentChunk.id))
    total_count = (await db.execute(count_stmt)).scalar() or 0

    stmt = (
        select(DocumentChunk)
        .order_by(DocumentChunk.id.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await db.execute(stmt)
    chunks = result.scalars().all()

    items = [
        {
            "id": c.id,
            "repository_name": c.repository_name,
            "file_path": c.file_path,
            "snippet": c.content[:150] + "..." if len(c.content) > 150 else c.content,
        }
        for c in chunks
    ]

    return SuccessEnvelope(
        message="Files and document chunks retrieved",
        data={"total": total_count, "limit": limit, "offset": offset, "items": items},
    )


@router.get("/status/{task_id}", response_model=SuccessEnvelope)
async def get_ingestion_status(
    task_id: uuid.UUID,
    db: AsyncSession = Depends(get_db_session),  # noqa: B008
) -> SuccessEnvelope:
    """Return durable processing status for an upload task."""
    task = await db.get(IngestionTask, task_id)
    if not task:
        return SuccessEnvelope(
            message="Ingestion task not found", data={"task_id": str(task_id)}
        )
    return SuccessEnvelope(
        message="Ingestion status retrieved",
        data={
            "task_id": str(task.task_id),
            "file_path": task.file_path,
            "status": task.status.value,
            "attempt_count": task.attempt_count,
            "error_type": task.error_type,
            "error_message": task.error_message,
            "updated_at": task.updated_at.isoformat(),
        },
    )
