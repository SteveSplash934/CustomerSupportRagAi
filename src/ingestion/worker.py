import asyncio
import json
import logging
import signal
import uuid
from urllib.parse import quote

import httpx

from src.core.adapters.minio_adapter import MinIOAdapter
from src.core.adapters.openrouter_adapter import OpenRouterAdapter
from src.core.adapters.redis_bus_adapter import RedisBusAdapter
from src.core.config import settings
from src.core.constants import (
    INGESTION_CONSUMER_GROUP,
    STREAM_INGESTION,
    STREAM_INGESTION_DLQ,
    IngestionStatus,
)
from src.core.database import AsyncSessionLocal
from src.core.models.document import IngestionTask
from src.ingestion.parser.extractors import DocumentExtractor
from src.ingestion.parser.markdown_parser import StructuralMarkdownParser
from src.ingestion.repository import IngestionRepository

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ingestion_worker")


class IngestionWorker:
    """Async Background Worker executing GitOps and Manual File Ingestion."""

    def __init__(self) -> None:
        self.redis_bus = RedisBusAdapter()
        self.minio_adapter = MinIOAdapter()
        self.openrouter_adapter = OpenRouterAdapter()
        self.parser = StructuralMarkdownParser()
        self.running = False
        self.consumer_name = "ingestion_worker_1"

    async def start(self) -> None:
        self.running = True
        await self.redis_bus.connect()
        await self.redis_bus.ensure_consumer_group(
            STREAM_INGESTION, INGESTION_CONSUMER_GROUP
        )
        logger.info(
            f"Ingestion Worker initialized and listening on stream '{STREAM_INGESTION}'"
        )

        while self.running:
            try:
                abandoned = await self.redis_bus.claim_abandoned(
                    STREAM_INGESTION, INGESTION_CONSUMER_GROUP, self.consumer_name
                )
                for message_id, message_data in abandoned:
                    await self.process_task(message_id, message_data)
                response = await self.redis_bus.redis.xreadgroup(  # type: ignore
                    groupname=INGESTION_CONSUMER_GROUP,
                    consumername=self.consumer_name,
                    streams={STREAM_INGESTION: ">"},
                    count=5,
                    block=2000,
                )

                if not response:
                    await asyncio.sleep(0.1)
                    continue

                for stream_name, messages in response:
                    for message_id, message_data in messages:
                        await self.process_task(message_id, message_data)

            except asyncio.CancelledError:
                logger.info("Worker loop cancelled.")
                break
            except Exception:
                logger.exception("Error in Ingestion Worker loop")
                await asyncio.sleep(1.0)

    async def process_task(self, message_id: str, message_data: dict) -> None:
        try:
            raw_payload = message_data.get("data", "{}")
            task = json.loads(raw_payload)
            task_id = task.get("task_id")
            source_type = task.get("source_type")
            trace_id = task.get("trace_id", "unknown")

            logger.info(
                f"Processing ingestion task [{task_id}] from {source_type} (Trace ID: {trace_id})"
            )
            await self._update_task_status(task_id, IngestionStatus.EMBEDDING, task)

            if source_type == "manual_upload":
                await self._process_manual_upload(task)
            elif source_type == "github_webhook":
                await self._process_github_webhook(task)
            elif source_type == "github_sync":
                await self._process_github_sync(task)
            else:
                raise ValueError(f"Unsupported ingestion source type: {source_type}")

            await self._update_task_status(task_id, IngestionStatus.INDEXED, task)
            # Acknowledge only after durable status persistence succeeds.
            await self.redis_bus.redis.xack(  # type: ignore
                STREAM_INGESTION, INGESTION_CONSUMER_GROUP, message_id
            )
            logger.info(f"Task [{task_id}] completed successfully.")

        except Exception as error:
            logger.exception(f"Failed to process ingestion task {message_id}")
            raw_payload = message_data.get("data", "{}")
            try:
                task = json.loads(raw_payload)
            except json.JSONDecodeError:
                task = {"raw_payload": raw_payload}
            dead_lettered, attempt_count = await self.redis_bus.retry_or_dead_letter(
                stream_name=STREAM_INGESTION,
                group_name=INGESTION_CONSUMER_GROUP,
                dead_letter_stream=STREAM_INGESTION_DLQ,
                message_id=message_id,
                payload=task,
                error=error,
            )
            await self._update_task_status(
                task.get("task_id"),
                IngestionStatus.FAILED if dead_lettered else IngestionStatus.QUEUED,
                task,
                attempt_count=attempt_count,
                error=error,
            )

    async def _update_task_status(
        self,
        task_id: str | None,
        status: IngestionStatus,
        task: dict,
        *,
        attempt_count: int | None = None,
        error: Exception | None = None,
    ) -> None:
        if not task_id:
            return
        async with AsyncSessionLocal() as session:
            record = await session.get(IngestionTask, uuid.UUID(task_id))
            if not record:
                record = IngestionTask(
                    task_id=uuid.UUID(task_id),
                    file_path=task.get("file_path", "unknown"),
                )
                session.add(record)
            record.status = status
            if attempt_count is not None:
                record.attempt_count = attempt_count
            record.error_type = type(error).__name__ if error else None
            record.error_message = str(error) if error else None
            await session.commit()

    async def _process_manual_upload(self, task: dict) -> None:
        file_path = task.get("file_path", "")
        repository_name = task.get("repository_name", "manual_uploads")

        if not DocumentExtractor.is_supported(file_path):
            raise ValueError(f"File '{file_path}' has unsupported format")

        file_bytes = await self.minio_adapter.download_file(file_path)
        raw_text = DocumentExtractor.extract_text(file_path, file_bytes)

        if not raw_text:
            raise ValueError(f"File '{file_path}' yielded empty content")

        await self._ingest_markdown_content(repository_name, file_path, raw_text)

    async def _process_github_webhook(self, task: dict) -> None:
        repository_name = task.get("repository_name")
        ref_raw = task.get("commit_sha") or task.get("ref", "main")
        clean_ref = ref_raw.replace("refs/heads/", "")
        commits = task.get("commits", [])

        if not repository_name:
            logger.warning("GitHub webhook payload missing repository name. Skipping.")
            return

        added_files: set[str] = set()
        modified_files: set[str] = set()
        removed_files: set[str] = set()

        for commit in commits:
            added_files.update(commit.get("added", []))
            modified_files.update(commit.get("modified", []))
            removed_files.update(commit.get("removed", []))

        # 1. Handle Removed Files (Delete chunks from pgvector)
        async with AsyncSessionLocal() as session:
            repo = IngestionRepository(session)
            for file_path in removed_files:
                if DocumentExtractor.is_supported(file_path):
                    logger.info(
                        f"GitOps Delete: Removing stale vector chunks for '{file_path}'"
                    )
                    await repo.delete_existing_chunks(repository_name, file_path)

        # 2. Handle Added & Modified Files
        files_to_process = [
            f
            for f in added_files.union(modified_files)
            if DocumentExtractor.is_supported(f)
        ]

        headers = {
            "Accept": "application/vnd.github.v3.raw",
            "User-Agent": "CustomerSupportRagAi-GitOps",
        }

        async with httpx.AsyncClient(timeout=25.0) as client:
            for file_path in files_to_process:
                api_url = f"https://api.github.com/repos/{repository_name}/contents/{file_path}"
                params = {"ref": clean_ref}

                logger.info(f"Fetching '{file_path}' via GitHub API (ref: {clean_ref})")
                res = await client.get(api_url, headers=headers, params=params)

                if res.status_code == 200 and res.content:
                    extracted_text = DocumentExtractor.extract_text(
                        file_path, res.content
                    )
                    if extracted_text:
                        await self._ingest_markdown_content(
                            repository_name, file_path, extracted_text
                        )
                else:
                    logger.error(
                        f"Failed to fetch '{file_path}' from GitHub API ({res.status_code}): {res.text}"
                    )

    async def _process_github_sync(self, task: dict) -> None:
        repository_name = task.get("repository_name")
        file_path = task.get("file_path", "")
        ref = task.get("ref", "main")
        if not repository_name or not DocumentExtractor.is_supported(file_path):
            raise ValueError("GitHub sync task is missing a supported repository file")

        headers = {
            "Accept": "application/vnd.github.v3.raw",
            "User-Agent": "CustomerSupportRagAi-GitOps",
        }
        if settings.GITHUB_TOKEN:
            headers["Authorization"] = f"Bearer {settings.GITHUB_TOKEN}"

        encoded_path = quote(file_path, safe="/")
        api_url = (
            f"https://api.github.com/repos/{repository_name}/contents/{encoded_path}"
        )
        async with httpx.AsyncClient(timeout=25.0) as client:
            response = await client.get(api_url, headers=headers, params={"ref": ref})
            response.raise_for_status()

        extracted_text = DocumentExtractor.extract_text(file_path, response.content)
        if not extracted_text:
            raise ValueError(f"GitHub file '{file_path}' yielded empty content")
        await self._ingest_markdown_content(repository_name, file_path, extracted_text)

    async def _ingest_markdown_content(
        self, repository_name: str, file_path: str, raw_text: str
    ) -> None:
        parsed_chunks = self.parser.parse(raw_text)
        logger.info(f"Parsed '{file_path}' into {len(parsed_chunks)} structural chunks")

        chunks_with_vectors: list[tuple[str, list[float]]] = []
        for chunk in parsed_chunks:
            clean_content = chunk.content.replace("\x00", "")
            embedding = await self.openrouter_adapter.generate_embedding(clean_content)
            chunks_with_vectors.append((clean_content, embedding))

        async with AsyncSessionLocal() as session:
            repo = IngestionRepository(session)
            await repo.delete_existing_chunks(repository_name, file_path)
            await repo.save_chunks(repository_name, file_path, chunks_with_vectors)

    async def stop(self) -> None:
        self.running = False
        await self.redis_bus.close()
        logger.info("Ingestion Worker stopped.")


async def main() -> None:
    worker = IngestionWorker()

    def signal_handler() -> None:
        asyncio.create_task(worker.stop())

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop = asyncio.get_running_loop()
            loop.add_signal_handler(sig, signal_handler)
        except NotImplementedError:
            pass

    await worker.start()


if __name__ == "__main__":
    asyncio.run(main())
