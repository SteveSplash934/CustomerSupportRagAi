import asyncio
import io
import json
import logging
import signal
import zipfile
import xml.etree.ElementTree as ET
import httpx

from src.core.adapters.minio_adapter import MinIOAdapter
from src.core.adapters.openrouter_adapter import OpenRouterAdapter
from src.core.adapters.redis_bus_adapter import RedisBusAdapter
from src.core.constants import INGESTION_CONSUMER_GROUP, STREAM_INGESTION
from src.core.database import AsyncSessionLocal
from src.ingestion.parser.markdown_parser import StructuralMarkdownParser
from src.ingestion.repository import IngestionRepository

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ingestion_worker")


def extract_text_from_docx(file_bytes: bytes) -> str:
    """Extracts human-readable paragraphs from a .docx file without external dependencies."""
    try:
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as docx:
            xml_content = docx.read("word/document.xml")
            tree = ET.fromstring(xml_content)
            paragraphs = []
            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            for p in tree.iter(f"{{{ns['w']}}}p"):
                texts = [
                    node.text
                    for node in p.iter(f"{{{ns['w']}}}t")
                    if node.text
                ]
                if texts:
                    paragraphs.append("".join(texts))
            return "\n\n".join(paragraphs)
    except Exception as e:
        logger.error(f"Failed to parse .docx file: {e}")
        return ""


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
            except Exception as e:
                logger.error(f"Error in Ingestion Worker loop: {e}", exc_info=True)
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

            if source_type == "manual_upload":
                await self._process_manual_upload(task)
            elif source_type == "github_webhook":
                await self._process_github_webhook(task)

            # Acknowledge Redis Stream message
            await self.redis_bus.redis.xack(  # type: ignore
                STREAM_INGESTION, INGESTION_CONSUMER_GROUP, message_id
            )
            logger.info(f"Task [{task_id}] completed successfully.")

        except Exception as e:
            logger.error(
                f"Failed to process ingestion task {message_id}: {e}", exc_info=True
            )

    async def _process_manual_upload(self, task: dict) -> None:
        file_path = task.get("file_path", "")
        repository_name = task.get("repository_name", "manual_uploads")

        file_bytes = await self.minio_adapter.download_file(file_path)

        # Parse file based on extension
        if file_path.lower().endswith(".docx"):
            raw_text = extract_text_from_docx(file_bytes)
        else:
            raw_text = file_bytes.decode("utf-8", errors="ignore")

        # Sanitize NULL bytes for PostgreSQL UTF8 compatibility
        raw_text = raw_text.replace("\x00", "").strip()

        if not raw_text:
            logger.warning(f"File '{file_path}' contains empty content. Skipping.")
            return

        await self._ingest_markdown_content(repository_name, file_path, raw_text)

    async def _process_github_webhook(self, task: dict) -> None:
        repository_name = task.get("repository_name")
        ref_raw = task.get("commit_sha") or task.get("ref", "main")
        # Clean git ref: strip "refs/heads/" so GitHub API receives "main" or commit SHA
        clean_ref = ref_raw.replace("refs/heads/", "")
        commits = task.get("commits", [])

        if not repository_name:
            logger.warning("GitHub webhook payload missing repository name. Skipping.")
            return

        added_files = set()
        modified_files = set()
        removed_files = set()

        for commit in commits:
            added_files.update(commit.get("added", []))
            modified_files.update(commit.get("modified", []))
            removed_files.update(commit.get("removed", []))

        # 1. Handle Removed Files (Delete chunks from pgvector)
        async with AsyncSessionLocal() as session:
            repo = IngestionRepository(session)
            for file_path in removed_files:
                logger.info(
                    f"GitOps Delete: Removing stale vector chunks for '{file_path}'"
                )
                await repo.delete_existing_chunks(repository_name, file_path)

        # 2. Handle Added & Modified Files
        files_to_process = added_files.union(modified_files)
        headers = {
            "Accept": "application/vnd.github.v3.raw",
            "User-Agent": "CustomerSupportRagAi-GitOps",
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            for file_path in files_to_process:
                # Official GitHub Contents API endpoint using clean ref
                api_url = f"https://api.github.com/repos/{repository_name}/contents/{file_path}"
                params = {"ref": clean_ref}

                logger.info(
                    f"Fetching file via GitHub API: {api_url} (ref: {clean_ref})"
                )
                res = await client.get(api_url, headers=headers, params=params)

                if res.status_code == 200 and res.text.strip():
                    clean_text = res.text.replace("\x00", "").strip()
                    await self._ingest_markdown_content(
                        repository_name, file_path, clean_text
                    )
                else:
                    logger.error(
                        f"Failed to fetch '{file_path}' from GitHub API ({res.status_code}): {res.text}"
                    )

    async def _ingest_markdown_content(
        self, repository_name: str, file_path: str, raw_text: str
    ) -> None:
        # Parse text into structural chunks
        parsed_chunks = self.parser.parse(raw_text)
        logger.info(
            f"Parsed '{file_path}' into {len(parsed_chunks)} structural chunks"
        )

        # Generate 2048-dim embeddings via OpenRouter
        chunks_with_vectors: list[tuple[str, list[float]]] = []
        for chunk in parsed_chunks:
            # Clean null bytes from chunk content
            clean_content = chunk.content.replace("\x00", "")
            embedding = await self.openrouter_adapter.generate_embedding(
                clean_content
            )
            chunks_with_vectors.append((clean_content, embedding))

        # Save to PostgreSQL (pgvector)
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