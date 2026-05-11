"""
WhatsApp Cloud API Client
Handles all outbound messaging: text, audio (TTS), read receipts, typing.
"""
import httpx
import logging
from pathlib import Path

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {settings.whatsapp_token}",
        "Content-Type": "application/json",
    }


async def send_text(to: str, text: str) -> dict:
    """Send a plain text message."""
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "text",
        "text": {"preview_url": False, "body": text},
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(settings.whatsapp_api_url, json=payload, headers=_headers())
        resp.raise_for_status()
        return resp.json()


async def send_audio(to: str, audio_url: str) -> dict:
    """
    Send an audio message (TTS reply).
    audio_url must be a publicly accessible HTTPS URL.
    """
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "audio",
        "audio": {"link": audio_url},
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(settings.whatsapp_api_url, json=payload, headers=_headers())
        resp.raise_for_status()
        return resp.json()


async def send_reaction(to: str, message_id: str, emoji: str = "🌙") -> dict:
    """React to a user message (acknowledgement)."""
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to,
        "type": "reaction",
        "reaction": {"message_id": message_id, "emoji": emoji},
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(settings.whatsapp_api_url, json=payload, headers=_headers())
        resp.raise_for_status()
        return resp.json()


async def mark_as_read(message_id: str) -> dict:
    """Mark incoming message as read (shows blue ticks)."""
    payload = {
        "messaging_product": "whatsapp",
        "status": "read",
        "message_id": message_id,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(settings.whatsapp_api_url, json=payload, headers=_headers())
        resp.raise_for_status()
        return resp.json()


async def download_media(media_id: str) -> bytes:
    """
    Download media (voice note or image) from WhatsApp servers.
    Step 1: Get media URL from media_id
    Step 2: Download the file bytes
    """
    headers = {"Authorization": f"Bearer {settings.whatsapp_token}"}

    async with httpx.AsyncClient(timeout=60) as client:
        # Step 1 — Get URL
        meta_url = f"https://graph.facebook.com/{settings.whatsapp_api_version}/{media_id}"
        meta_resp = await client.get(meta_url, headers=headers)
        meta_resp.raise_for_status()
        media_url = meta_resp.json()["url"]

        # Step 2 — Download bytes
        dl_resp = await client.get(media_url, headers=headers)
        dl_resp.raise_for_status()
        return dl_resp.content
