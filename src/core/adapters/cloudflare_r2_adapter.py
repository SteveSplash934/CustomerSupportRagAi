import asyncio
import boto3
from botocore.config import Config
from src.core.config import settings
from src.core.ports.storage_port import AbstractStorageProvider


class CloudflareR2Adapter(AbstractStorageProvider):
    """Production Adapter using S3-compatible API for Cloudflare R2."""

    def __init__(self) -> None:
        self.bucket_name = settings.R2_BUCKET_NAME
        self.s3_client = boto3.client(
            "s3",
            endpoint_url=settings.R2_ENDPOINT_URL,
            aws_access_key_id=settings.R2_ACCESS_KEY_ID,
            aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
            config=Config(signature_version="s3v4"),
            region_name="auto",
        )

    def _sync_upload(self, file_bytes: bytes, destination_key: str, content_type: str) -> str:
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

    async def upload_file(
        self, file_bytes: bytes, destination_key: str, content_type: str
    ) -> str:
        return await asyncio.to_thread(
            self._sync_upload, file_bytes, destination_key, content_type
        )

    async def download_file(self, file_key: str) -> bytes:
        return await asyncio.to_thread(self._sync_download, file_key)