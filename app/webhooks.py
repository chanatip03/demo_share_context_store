# import json
# import uuid
# from fastapi import APIRouter, Request, HTTPException
# from sqlalchemy.exc import IntegrityError
# from app.database import SessionLocal
# from app.security import verify_github_signature, verify_plane_signature
# from app.services.ingestion_service import save_event, ingest_github, ingest_plane
#
# router = APIRouter(prefix="/webhooks", tags=["webhooks"])
#
#
# @router.post("/github")
# async def github_webhook(request: Request):
#     body = await request.body()
#     verify_github_signature(body, request.headers.get("x-hub-signature-256"))
#     try:
#         payload = json.loads(body)
#     except json.JSONDecodeError:
#         raise HTTPException(status_code=400, detail="Invalid JSON")
#     event_type = request.headers.get("x-github-event", "unknown")
#     delivery_id = request.headers.get("x-github-delivery") or str(uuid.uuid4())
#     async with SessionLocal() as session:
#         try:
#             inserted = await save_event(session, "github", delivery_id, event_type, payload)
#             if not inserted:
#                 return {"ok": True, "duplicate": True}
#             await ingest_github(session, event_type, payload)
#             await session.commit()
#         except IntegrityError:
#             await session.rollback()
#             return {"ok": True, "duplicate": True}
#     return {"ok": True, "source": "github", "event": event_type}
#
#
# @router.post("/plane")
# async def plane_webhook(request: Request):
#     body = await request.body()
#     verify_plane_signature(body, request.headers.get("x-plane-signature") or request.headers.get("x-signature"))
#     try:
#         payload = json.loads(body)
#     except json.JSONDecodeError:
#         raise HTTPException(status_code=400, detail="Invalid JSON")
#     event_type = str(payload.get("event") or payload.get("event_type") or payload.get("type") or "unknown")
#     delivery_id = request.headers.get("x-plane-delivery") or str(payload.get("webhook_id") or uuid.uuid4())
#     async with SessionLocal() as session:
#         try:
#             inserted = await save_event(session, "plane", delivery_id, event_type, payload)
#             if not inserted:
#                 return {"ok": True, "duplicate": True}
#             await ingest_plane(session, event_type, payload)
#             await session.commit()
#         except IntegrityError:
#             await session.rollback()
#             return {"ok": True, "duplicate": True}
#     return {"ok": True, "source": "plane", "event": event_type}


import json
import uuid
import hashlib
import hmac

from pathlib import Path
from datetime import datetime, timezone

from fastapi import APIRouter, Request, HTTPException

from app.config import settings


router = APIRouter()

# Store webhook logs in JSONL files
TEMP_DIR = Path("temp")
TEMP_DIR.mkdir(parents=True, exist_ok=True)


def verify_github_signature(body: bytes, signature: str | None):
    """Verify GitHub webhook signature using HMAC SHA256."""

    secret = settings.github_webhook_secret

    if not secret:
        raise HTTPException(
            status_code=500,
            detail="GitHub webhook secret is not configured",
        )

    if not signature:
        raise HTTPException(
            status_code=401,
            detail="Missing GitHub signature",
        )

    expected_signature = "sha256=" + hmac.new(
        secret.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_signature, signature):
        raise HTTPException(
            status_code=401,
            detail="Invalid GitHub signature",
        )


def verify_plane_signature(body: bytes, signature: str | None):
    """Verify Plane webhook signature using HMAC SHA256."""

    secret = settings.plane_webhook_secret

    if not secret:
        raise HTTPException(
            status_code=500,
            detail="Plane webhook secret is not configured",
        )

    if not signature:
        raise HTTPException(
            status_code=401,
            detail="Missing Plane signature",
        )

    expected_signature = hmac.new(
        secret.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_signature, signature):
        raise HTTPException(
            status_code=401,
            detail="Invalid Plane signature",
        )


async def save_webhook_to_file(
    source: str,
    delivery_id: str,
    event_type: str,
    payload: dict,
):
    """Append one webhook event to a JSONL file."""

    file_path = TEMP_DIR / f"{source}.jsonl"

    record = {
        "received_at": datetime.now(timezone.utc).isoformat(),
        "source": source,
        "delivery_id": delivery_id,
        "event": event_type,
        "payload": payload,
    }

    try:
        with file_path.open("a", encoding="utf-8") as file:
            file.write(
                json.dumps(record, ensure_ascii=False) + "\n"
            )
    except OSError as error:
        raise HTTPException(
            status_code=500,
            detail=f"Unable to save webhook: {error}",
        )


@router.post("/github")
async def github_webhook(request: Request):
    """Receive and store GitHub webhook events."""

    body = await request.body()

    verify_github_signature(
        body,
        request.headers.get("x-hub-signature-256"),
    )

    try:
        payload = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON",
        )

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=400,
            detail="Webhook payload must be a JSON object",
        )

    event_type = request.headers.get(
        "x-github-event", "unknown"
    )

    delivery_id = (
        request.headers.get("x-github-delivery")
        or str(uuid.uuid4())
    )

    await save_webhook_to_file(
        source="github",
        delivery_id=delivery_id,
        event_type=event_type,
        payload=payload,
    )

    return {
        "ok": True,
        "source": "github",
        "event": event_type,
        "delivery_id": delivery_id,
    }


@router.post("/plane")
async def plane_webhook(request: Request):
    """Receive and store Plane webhook events."""

    body = await request.body()

    verify_plane_signature(
        body,
        request.headers.get("x-plane-signature")
        or request.headers.get("x-signature"),
    )

    try:
        payload = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON",
        )

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=400,
            detail="Webhook payload must be a JSON object",
        )

    event_type = str(
        payload.get("event")
        or payload.get("event_type")
        or payload.get("type")
        or "unknown"
    )

    delivery_id = (
        request.headers.get("x-plane-delivery")
        or str(payload.get("webhook_id") or uuid.uuid4())
    )

    await save_webhook_to_file(
        source="plane",
        delivery_id=delivery_id,
        event_type=event_type,
        payload=payload,
    )

    return {
        "ok": True,
        "source": "plane",
        "event": event_type,
        "delivery_id": delivery_id,
    }
