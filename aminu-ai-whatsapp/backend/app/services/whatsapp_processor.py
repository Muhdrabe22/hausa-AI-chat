"""
WhatsApp Message Processor
Extracts message type from Meta webhook payload and routes to the
correct service (LLM, STT+LLM, or Vision+LLM).

Supported incoming message types:
  text    → LLM → text reply (+ optional TTS)
  audio   → Whisper STT → LLM → text + audio reply
  image   → Vision → LLM context → text reply
  sticker → polite text response
  other   → unsupported message notice
"""
import logging
import tempfile
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.chat import Session as ChatSession, Message, SenderRole, MessageType
from app.services import llm, stt, tts, whatsapp_client
from app.services.vision import describe_image
from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

# Per-user session cache: phone_number → session_id
# In production, store this in Redis for multi-worker setups
_user_sessions: dict[str, str] = {}


async def process_message(payload: dict, db: AsyncSession) -> None:
    """
    Main entry point called by the webhook handler.
    Parses the Meta webhook payload and dispatches to the right handler.
    """
    try:
        entry = payload["entry"][0]
        changes = entry["changes"][0]["value"]

        # Ignore status updates (delivered, read receipts from our own messages)
        if "statuses" in changes and "messages" not in changes:
            return

        messages = changes.get("messages", [])
        if not messages:
            return

        msg = messages[0]
        from_number = msg["from"]           # e.g. "2348012345678"
        message_id  = msg["id"]
        msg_type    = msg["type"]           # text | audio | image | sticker | ...

        # Mark as read immediately (shows blue ticks)
        try:
            await whatsapp_client.mark_as_read(message_id)
        except Exception:
            pass

        logger.info(f"WA message from {from_number}: type={msg_type}")

        # Route by type
        if msg_type == "text":
            text = msg["text"]["body"]
            await _handle_text(from_number, message_id, text, db)

        elif msg_type == "audio":
            media_id = msg["audio"]["id"]
            await _handle_voice(from_number, message_id, media_id, db)

        elif msg_type == "image":
            media_id = msg["image"]["id"]
            caption  = msg["image"].get("caption", "")
            await _handle_image(from_number, message_id, media_id, caption, db)

        elif msg_type == "sticker":
            await whatsapp_client.send_text(from_number, "😄 Na karɓi sticker ɗinka! / Got your sticker!")

        else:
            await whatsapp_client.send_text(
                from_number,
                "Ina haƙuri, ban iya karanta irin wannan nau'in saƙo ba.\n"
                "Sorry, I can't process that message type yet. "
                "Please send text, a voice note, or an image."
            )

    except (KeyError, IndexError) as e:
        logger.warning(f"Unexpected webhook payload structure: {e}")
    except Exception as e:
        logger.error(f"Error processing WhatsApp message: {e}", exc_info=True)


# ─── Handlers ────────────────────────────────────────────────

async def _handle_text(from_number: str, message_id: str, text: str, db: AsyncSession):
    """Text message → LLM → text reply."""
    history, session_id = await _get_history(from_number, db)

    # Save user message
    session_id = await _save_message(
        db, session_id, from_number, SenderRole.user,
        text, MessageType.text
    )
    _user_sessions[from_number] = session_id

    # Generate reply
    reply = await llm.generate_response(history, text)

    # Save assistant message
    await _save_message(db, session_id, from_number, SenderRole.assistant, reply, MessageType.text)

    # Send reply
    # WhatsApp has a 4096 char limit per message — chunk if needed
    for chunk in _chunk_text(reply, 4000):
        await whatsapp_client.send_text(from_number, chunk)


async def _handle_voice(from_number: str, message_id: str, media_id: str, db: AsyncSession):
    """Voice note → Whisper STT → LLM → text + audio reply."""
    # React to show we received it
    await whatsapp_client.send_reaction(from_number, message_id, "🎙️")

    # Download audio from WhatsApp servers
    audio_bytes = await whatsapp_client.download_media(media_id)

    # Save to temp file
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = str(upload_dir / f"wa_{from_number}_{media_id}.ogg")
    with open(tmp_path, "wb") as f:
        f.write(audio_bytes)

    # Transcribe (hint Hausa but allow auto-detect)
    try:
        result = await stt.transcribe_audio(tmp_path, language=None)
        user_text     = result["text"]
        detected_lang = result["language"]
    except Exception as e:
        logger.error(f"STT failed: {e}")
        await whatsapp_client.send_text(
            from_number,
            "Ina haƙuri, ban ji saƙon murya ɗinka ba. Da fatan za a sake aika. / "
            "Sorry, I couldn't transcribe your voice note. Please try again."
        )
        return

    if not user_text.strip():
        await whatsapp_client.send_text(from_number, "Ba a ji murya ba. / No speech detected.")
        return

    # Echo transcription back so user knows what was heard
    await whatsapp_client.send_text(from_number, f"_🎙️ Na ji: \"{user_text}\"_")

    # Get history and generate reply
    history, session_id = await _get_history(from_number, db)

    session_id = await _save_message(
        db, session_id, from_number, SenderRole.user,
        user_text, MessageType.voice,
        audio_url=f"/uploads/wa_{from_number}_{media_id}.ogg",
        language_detected=detected_lang,
    )
    _user_sessions[from_number] = session_id

    reply = await llm.generate_response(history, user_text)

    # Generate TTS audio reply
    tts_path = ""
    try:
        tts_path = await tts.synthesize(reply, language=detected_lang)
    except Exception as e:
        logger.warning(f"TTS failed: {e}")

    await _save_message(
        db, session_id, from_number, SenderRole.assistant,
        reply, MessageType.voice,
        tts_url=tts_path or None,
        language_detected=detected_lang,
    )

    # Send text reply
    for chunk in _chunk_text(reply, 4000):
        await whatsapp_client.send_text(from_number, chunk)

    # Send audio reply if TTS succeeded and we have a public URL
    # NOTE: audio_url must be publicly accessible HTTPS for WhatsApp to fetch it
    if tts_path and settings.app_env == "production":
        public_base = settings.allowed_origins.split(",")[0].rstrip("/")
        audio_public_url = f"{public_base}/uploads/tts/{Path(tts_path).name}"
        try:
            await whatsapp_client.send_audio(from_number, audio_public_url)
        except Exception as e:
            logger.warning(f"Failed to send audio reply: {e}")


async def _handle_image(from_number: str, message_id: str, media_id: str, caption: str, db: AsyncSession):
    """Image → Vision model description → LLM for context → text reply."""
    await whatsapp_client.send_reaction(from_number, message_id, "👁️")

    # Download image
    image_bytes = await whatsapp_client.download_media(media_id)

    # Detect user's preferred language from history
    history, session_id = await _get_history(from_number, db)
    user_lang = "ha"  # default Hausa; could be smarter with lang detection

    # Get image description from vision model
    try:
        description = await describe_image(image_bytes, user_lang=user_lang)
    except Exception as e:
        logger.error(f"Vision failed: {e}")
        description = "Hoton ya zo amma ba zan iya bayyana shi yanzu ba."

    # If user added a caption, use it as a question about the image
    if caption:
        user_prompt = f"[User sent an image. Description: {description}]\nUser also said: {caption}"
    else:
        user_prompt = f"[User sent an image. Description: {description}]\nPlease respond about this image."

    # Generate LLM reply
    reply = await llm.generate_response(history, user_prompt)

    session_id = await _save_message(
        db, session_id, from_number, SenderRole.user,
        f"[Image] {caption or description[:100]}",
        MessageType.text,
    )
    _user_sessions[from_number] = session_id

    await _save_message(db, session_id, from_number, SenderRole.assistant, reply, MessageType.text)

    for chunk in _chunk_text(reply, 4000):
        await whatsapp_client.send_text(from_number, chunk)


# ─── Helpers ─────────────────────────────────────────────────

async def _get_history(from_number: str, db: AsyncSession) -> tuple[list[dict], str | None]:
    """Load conversation history for a WhatsApp number."""
    session_id = _user_sessions.get(from_number)
    if not session_id:
        return [], None

    try:
        import uuid
        result = await db.execute(
            select(Message)
            .where(Message.session_id == uuid.UUID(session_id))
            .order_by(Message.created_at)
            .limit(40)
        )
        history = [{"role": m.role.value, "content": m.content} for m in result.scalars().all()]
        return history, session_id
    except Exception:
        return [], None


async def _save_message(
    db: AsyncSession,
    session_id: str | None,
    from_number: str,
    role: SenderRole,
    content: str,
    msg_type: MessageType,
    audio_url: str = None,
    tts_url: str = None,
    language_detected: str = None,
) -> str:
    """Save a message to DB, creating a session if needed. Returns session_id."""
    import uuid as _uuid

    if not session_id:
        session = ChatSession(
            title=f"WhatsApp: {from_number} — {content[:50]}",
            language=language_detected or "ha",
        )
        db.add(session)
        await db.flush()
        session_id = str(session.id)
    else:
        session = await db.get(ChatSession, _uuid.UUID(session_id))
        if not session:
            session = ChatSession(title=f"WhatsApp: {from_number}", language="ha")
            db.add(session)
            await db.flush()
            session_id = str(session.id)

    msg = Message(
        session_id=_uuid.UUID(session_id),
        role=role,
        content=content,
        message_type=msg_type,
        audio_url=audio_url,
        tts_url=tts_url,
        language_detected=language_detected,
    )
    db.add(msg)
    return session_id


def _chunk_text(text: str, max_len: int) -> list[str]:
    """Split long text into WhatsApp-safe chunks at sentence boundaries."""
    if len(text) <= max_len:
        return [text]
    chunks = []
    while text:
        if len(text) <= max_len:
            chunks.append(text)
            break
        split_at = text.rfind(". ", 0, max_len)
        if split_at == -1:
            split_at = max_len
        else:
            split_at += 1
        chunks.append(text[:split_at].strip())
        text = text[split_at:].strip()
    return chunks
