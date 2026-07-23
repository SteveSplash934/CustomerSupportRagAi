import uuid
from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from src.core.constants import STREAM_INGESTION
from src.core.database import get_db_session
from src.core.models.document import DocumentChunk
from src.core.schemas.envelope import SuccessEnvelope
from src.gateway.dependencies import get_minio_adapter, get_redis_bus

router = APIRouter(prefix="/api/v1/files", tags=["File Management"])


@router.post("/upload", status_code=status.HTTP_201_CREATED, response_model=SuccessEnvelope)
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
    minio_adapter=Depends(get_minio_adapter),
    redis_bus=Depends(get_redis_bus),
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

    await redis_bus.publish_event(STREAM_INGESTION, task_payload)

    return SuccessEnvelope(
        message="File uploaded successfully and ingestion task queued",
        data={"task_id": task_id, "file_key": file_key, "trace_id": trace_id},
    )


@router.get("/list", response_model=SuccessEnvelope)
async def list_files(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db_session),
) -> SuccessEnvelope:
    """Lists indexed document chunks with pagination."""
    count_stmt = select(func.count(DocumentChunk.id))
    total_count = (await db.execute(count_stmt)).scalar() or 0

    stmt = select(DocumentChunk).order_by(DocumentChunk.id.desc()).offset(offset).limit(limit)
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