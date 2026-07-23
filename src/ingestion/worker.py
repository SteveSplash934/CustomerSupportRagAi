import asyncio
import json
import logging
import signal

from src.core.adapters.minio_adapter import MinIOAdapter
from src.core.adapters.openrouter_adapter import OpenRouterAdapter
from src.core.adapters.redis_bus_adapter import RedisBusAdapter
from src.core.constants import INGESTION_CONSUMER_GROUP, STREAM_INGESTION
from src.core.database import AsyncSessionLocal
from src.ingestion.parser.markdown_parser import StructuralMarkdownParser
from src.ingestion.repository import IngestionRepository

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ingestion_worker")


class IngestionWorker:
    """Async Background Worker for processing document ingestion tasks."""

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
                # Read pending events from stream:ingestion
                response = await self.redis_bus.redis.xreadgroup( # type: ignore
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
            except Exception as e:
                logger.error(f"Error in Ingestion Worker loop: {e}", exc_info=True)
                await asyncio.sleep(1.0)

    async def process_task(self, message_id: str, message_data: dict) -> None:
        try:
            raw_payload = message_data.get("data", "{}")
            task = json.loads(raw_payload)
            task_id = task.get("task_id")
            source_type = task.get("source_type")
            repository_name = task.get("repository_name", "manual_uploads")
            file_path = task.get("file_path")
            trace_id = task.get("trace_id", "unknown")

            logger.info(
                f"Processing task [{task_id}] from {source_type} for path '{file_path}' (Trace ID: {trace_id})"
            )

            # Retrieve raw file text
            raw_markdown = ""
            if source_type == "manual_upload":
                file_bytes = await self.minio_adapter.download_file(file_path)
                raw_markdown = file_bytes.decode("utf-8", errors="ignore")
            elif source_type == "github_webhook":
                raw_markdown = task.get("raw_content", "")

            if not raw_markdown.strip():
                logger.warning(f"Task [{task_id}] contains empty text content. Skipping.")
                await self.redis_bus.redis.xack( # type: ignore
                    STREAM_INGESTION, INGESTION_CONSUMER_GROUP, message_id
                )
                return

            # 1. Parse Markdown into structural chunks
            parsed_chunks = self.parser.parse(raw_markdown)
            logger.info(
                f"Task [{task_id}] parsed into {len(parsed_chunks)} structural chunks"
            )

            # 2. Generate 1024-dim embeddings for each chunk via Nemotron Embeddings
            chunks_with_vectors: list[tuple[str, list[float]]] = []
            for chunk in parsed_chunks:
                embedding = await self.openrouter_adapter.generate_embedding(
                    chunk.content
                )
                chunks_with_vectors.append((chunk.content, embedding))

            # 3. Save chunks to database via IngestionRepository
            async with AsyncSessionLocal() as session:
                repo = IngestionRepository(session)
                await repo.delete_existing_chunks(repository_name, file_path)
                await repo.save_chunks(repository_name, file_path, chunks_with_vectors)

            # Acknowledge Redis message
            await self.redis_bus.redis.xack( # type: ignore
                STREAM_INGESTION, INGESTION_CONSUMER_GROUP, message_id
            )
            logger.info(f"Task [{task_id}] completed successfully.")

        except Exception as e:
            logger.error(
                f"Failed to process ingestion task {message_id}: {e}", exc_info=True
            )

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
            pass  # Windows signal handler fallback

    await worker.start()


if __name__ == "__main__":
    asyncio.run(main())