"""
WhatsApp Webhook Router
GET  /api/whatsapp/webhook  — Meta webhook verification (one-time setup)
POST /api/whatsapp/webhook  — Incoming messages from Meta
GET  /api/whatsapp/status   — Health + config check
"""
import logging
import hmac
import hashlib
from typing import Any

from fastapi import APIRouter, Request, Response, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.core.config import get_settings
from app.services.whatsapp_processor import process_message

router = APIRouter(prefix="/api/whatsapp", tags=["whatsapp"])
settings = get_settings()
logger = logging.getLogger(__name__)


# ─── Webhook Verification (GET) ──────────────────────────────

@router.get("/webhook")
async def verify_webhook(request: Request):
    """
    Meta calls this once when you register the webhook URL in the
    Meta Developer Portal. It sends hub.challenge which we must echo back.
    """
    params = dict(request.query_params)
    mode      = params.get("hub.mode")
    token     = params.get("hub.verify_token")
    challenge = params.get("hub.challenge")

    if mode == "subscribe" and token == settings.whatsapp_verify_token:
        logger.info("WhatsApp webhook verified successfully")
        return Response(content=challenge, media_type="text/plain")

    logger.warning(f"Webhook verification failed: mode={mode}, token={token}")
    raise HTTPException(status_code=403, detail="Verification failed")


# ─── Incoming Messages (POST) ────────────────────────────────

@router.post("/webhook")
async def receive_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Meta sends all incoming messages here.
    We verify the X-Hub-Signature-256 header, then process in background
    so we can return 200 immediately (Meta requires <5s response).
    """
    body_bytes = await request.body()

    # Verify signature (optional but strongly recommended in production)
    _verify_signature(body_bytes, request.headers.get("X-Hub-Signature-256", ""))

    try:
        payload = await request.json()
        logger.debug(f"WA webhook payload: {payload}")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    # Process in background — return 200 immediately
    background_tasks.add_task(process_message, payload, db)

    return {"status": "ok"}


# ─── Status endpoint ─────────────────────────────────────────

@router.get("/status")
async def whatsapp_status():
    """Quick health check for WhatsApp integration."""
    configured = bool(settings.whatsapp_token and settings.whatsapp_phone_number_id)
    return {
        "whatsapp_configured": configured,
        "phone_number_id":     settings.whatsapp_phone_number_id or "not set",
        "api_version":         settings.whatsapp_api_version,
        "verify_token":        settings.whatsapp_verify_token,
        "features": {
            "text":  True,
            "voice": True,   # Whisper STT
            "image": True,   # Qwen2-VL vision
            "tts":   True,   # Coqui / gTTS
        },
    }


# ─── Signature Verification ──────────────────────────────────

def _verify_signature(body: bytes, signature_header: str) -> None:
    """
    Verify X-Hub-Signature-256 from Meta.
    Uses your WhatsApp App Secret (add WHATSAPP_APP_SECRET to .env for production).
    Skipped in development if secret not configured.
    """
    app_secret = getattr(settings, "whatsapp_app_secret", "")
    if not app_secret:
        return  # Skip in dev

    if not signature_header.startswith("sha256="):
        raise HTTPException(status_code=403, detail="Missing signature")

    expected = hmac.new(
        app_secret.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()

    received = signature_header.removeprefix("sha256=")

    if not hmac.compare_digest(expected, received):
        raise HTTPException(status_code=403, detail="Invalid signature")
