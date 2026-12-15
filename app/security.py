import hashlib
import hmac
from fastapi import HTTPException, Request
from app.config import settings


def verify_github_signature(body: bytes, signature: str | None):
    if not settings.github_webhook_secret:
        raise HTTPException(status_code=503, detail="GitHub webhook secret is not configured")
    if not signature or not signature.startswith("sha256="):
        raise HTTPException(status_code=401, detail="Missing or invalid GitHub signature")
    digest = hmac.new(settings.github_webhook_secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest("sha256=" + digest, signature):
        raise HTTPException(status_code=401, detail="Invalid GitHub signature")


def verify_plane_signature(body: bytes, signature: str | None):
    if not settings.plane_webhook_secret:
        raise HTTPException(status_code=503, detail="Plane webhook secret is not configured")
    if not signature:
        raise HTTPException(status_code=401, detail="Missing Plane signature")
    # Plane installations/integrations may use different signature headers.
    # This endpoint expects an HMAC-SHA256 hex digest configured by this service.
    digest = hmac.new(settings.plane_webhook_secret.encode(), body, hashlib.sha256).hexdigest()
    candidate = signature.removeprefix("sha256=")
    if not hmac.compare_digest(digest, candidate):
        raise HTTPException(status_code=401, detail="Invalid Plane signature")


async def verify_mcp_access(request: Request):
    token = settings.mcp_bearer_token
    if token:
        auth = request.headers.get("authorization", "")
        if not hmac.compare_digest(auth, f"Bearer {token}"):
            raise HTTPException(status_code=401, detail="Unauthorized")
