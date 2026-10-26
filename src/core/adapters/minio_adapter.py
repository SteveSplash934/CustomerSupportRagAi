import asyncio
import logging
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from src.core.config import settings
from src.core.ports.storage_port import AbstractStorageProvider

logger = logging.getLogger(__name__)


class MinIOAdapter(AbstractStorageProvider):
    """Production Adapter for MinIO Object Storage using S3 API."""

    def __init__(self) -> None:
        self.bucket_name = settings.MINIO_BUCKET_NAME
        self.s3_client = boto3.client(
            "s3",
            endpoint_url=settings.MINIO_ENDPOINT_URL,
            aws_access_key_id=settings.MINIO_ACCESS_KEY,
            aws_secret_access_key=settings.MINIO_SECRET_KEY,
            config=Config(signature_version="s3v4"),
            region_name="us-east-1",
        )
        self._ensure_bucket_exists()

    def _ensure_bucket_exists(self) -> None:
        """Helper method to verify or create the target MinIO bucket."""
        try:
            self.s3_client.head_bucket(Bucket=self.bucket_name)
        except Exception:
            try:
                self.s3_client.create_bucket(Bucket=self.bucket_name)
                logger.info(f"Created MinIO bucket: {self.bucket_name}")
            except Exception as create_err:
                logger.warning(
                    f"Bucket check/create handled: {create_err}"
                )

    def _sync_upload(
        self, file_bytes: bytes, destination_key: str, content_type: str
    ) -> str:
        self._ensure_bucket_exists()
        self.s3_client.put_object(
            Bucket=self.bucket_name,
            Key=destination_key,
            Body=file_bytes,
            ContentType=content_type,
        )
        return destination_key

    def _sync_download(self, file_key: str) -> bytes:
        response = self.s3_client.get_object(
            Bucket=self.bucket_name,
            Key=file_key,
        )
        return response["Body"].read()

    def ping(self) -> bool:
        """Check MinIO bucket reachability for health checks."""
        try:
            self.s3_client.head_bucket(Bucket=self.bucket_name)
            return True
        except Exception:
            return False

    async def upload_file(
        self, file_bytes: bytes, destination_key: str, content_type: str
    ) -> str:
        return await asyncio.to_thread(
            self._sync_upload, file_bytes, destination_key, content_type
        )

    async def download_file(self, file_key: str) -> bytes:
        return await asyncio.to_thread(self._sync_download, file_key)