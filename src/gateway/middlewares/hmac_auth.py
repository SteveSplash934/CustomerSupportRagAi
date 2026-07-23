import hashlib
import hmac
from fastapi import HTTPException, Request, status
from src.core.config import settings


async def verify_github_hmac_signature(request: Request) -> bytes:
    """Dependency verifying GitHub HMAC SHA-256 signature."""
    signature_header = request.headers.get("X-Hub-Signature-256")
    body_bytes = await request.body()

    if not settings.GITHUB_WEBHOOK_SECRET:
        # If secret is not set in dev, pass through
        return body_bytes

    if not signature_header:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing X-Hub-Signature-256 header",
        )

    expected_signature = "sha256=" + hmac.new(
        settings.GITHUB_WEBHOOK_SECRET.encode("utf-8"),
        body_bytes,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_signature, signature_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid GitHub webhook HMAC signature",
        )

    return body_bytes