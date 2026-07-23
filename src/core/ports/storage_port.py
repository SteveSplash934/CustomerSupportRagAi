from abc import ABC, abstractmethod


class AbstractStorageProvider(ABC):
    @abstractmethod
    async def upload_file(
        self, file_bytes: bytes, destination_key: str, content_type: str
    ) -> str:
        """Uploads raw bytes to object storage and returns the file key."""
        pass

    @abstractmethod
    async def download_file(self, file_key: str) -> bytes:
        """Downloads raw file bytes from object storage using the file key."""
        pass