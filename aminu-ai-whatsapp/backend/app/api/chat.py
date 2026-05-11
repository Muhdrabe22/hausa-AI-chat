"""
Chat API Router
POST /api/chat          – text chat
POST /api/voice         – voice message (upload audio → STT → LLM → TTS)
GET  /api/sessions      – list sessions
GET  /api/sessions/{id} – get session with messages
DELETE /api/sessions/{id}
GET  /api/stream/{session_id} – SSE streaming response
"""
import os
import uuid
import logging
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import StreamingResponse, FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.db.base import get_db
from app.models.chat import Session as ChatSession, Message, SenderRole, MessageType
from app.core.schemas import (
    ChatRequest, ChatResponse, MessageResponse, SessionResponse,
    VoiceTranscribeResponse, HealthResponse,
)
from app.core.config import get_settings
from app.services import llm, stt, tts

router = APIRouter(prefix="/api", tags=["chat"])
settings = get_settings()
logger = logging.getLogger(__name__)


# ─── Health ──────────────────────────────────────────────────

@router.get("/health", response_model=HealthResponse)
async def health():
    backend = "runpod" if settings.runpod_api_key else "local_ollama"
    return {
        "status": "ok",
        "llm_backend": backend,
        "whisper_model": settings.whisper_model,
    }


# ─── Sessions ────────────────────────────────────────────────

@router.get("/sessions", response_model=list[SessionResponse])
async def list_sessions(db: AsyncSession = Depends(get_db), limit: int = 20):
    result = await db.execute(
        select(ChatSession).order_by(desc(ChatSession.created_at)).limit(limit)
    )
    return result.scalars().all()


@router.get("/sessions/{session_id}")
async def get_session(session_id: str, db: AsyncSession = Depends(get_db)):
    sess = await db.get(ChatSession, uuid.UUID(session_id))
    if not sess:
        raise HTTPException(404, "Session not found")
    result = await db.execute(
        select(Message)
        .where(Message.session_id == sess.id)
        .order_by(Message.created_at)
    )
    messages = result.scalars().all()
    return {
        "session": SessionResponse.model_validate(sess),
        "messages": [MessageResponse.model_validate(m) for m in messages],
    }


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(session_id: str, db: AsyncSession = Depends(get_db)):
    sess = await db.get(ChatSession, uuid.UUID(session_id))
    if not sess:
        raise HTTPException(404, "Session not found")
    await db.delete(sess)


# ─── Text Chat ───────────────────────────────────────────────

@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, db: AsyncSession = Depends(get_db)):
    # Get or create session
    if req.session_id:
        session = await db.get(ChatSession, uuid.UUID(req.session_id))
        if not session:
            raise HTTPException(404, "Session not found")
    else:
        title = req.message[:60] + ("..." if len(req.message) > 60 else "")
        session = ChatSession(title=title)
        db.add(session)
        await db.flush()

    # Load history
    result = await db.execute(
        select(Message)
        .where(Message.session_id == session.id)
        .order_by(Message.created_at)
        .limit(40)
    )
    history = [
        {"role": m.role.value, "content": m.content}
        for m in result.scalars().all()
    ]

    # Save user message
    user_msg = Message(
        session_id=session.id,
        role=SenderRole.user,
        content=req.message,
        message_type=MessageType.text,
    )
    db.add(user_msg)
    await db.flush()

    # Generate LLM reply
    reply_text = await llm.generate_response(history, req.message)

    # Optional TTS
    tts_url = None
    if req.generate_tts and reply_text:
        try:
            audio_path = await tts.synthesize(reply_text)
            tts_url = f"/api/audio/{Path(audio_path).name}" if audio_path else None
        except Exception as e:
            logger.warning(f"TTS generation failed: {e}")

    # Save assistant message
    asst_msg = Message(
        session_id=session.id,
        role=SenderRole.assistant,
        content=reply_text,
        message_type=MessageType.text,
        tts_url=tts_url,
    )
    db.add(asst_msg)

    return ChatResponse(
        session_id=str(session.id),
        user_message=MessageResponse.model_validate(user_msg),
        assistant_message=MessageResponse.model_validate(asst_msg),
    )


# ─── Voice Message ───────────────────────────────────────────

@router.post("/voice", response_model=ChatResponse)
async def voice_chat(
    audio: UploadFile = File(...),
    session_id: Optional[str] = Form(None),
    language_hint: Optional[str] = Form(None),   # 'ha', 'en', or None for auto
    generate_tts: bool = Form(True),
    db: AsyncSession = Depends(get_db),
):
    # Validate file size
    content = await audio.read()
    max_bytes = settings.max_audio_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(413, f"Audio file too large (max {settings.max_audio_size_mb}MB)")

    # Save audio to disk
    audio_path = await stt.save_upload(content, audio.filename or "voice.webm")
    audio_url = f"/api/audio/{Path(audio_path).name}"

    # Transcribe
    try:
        transcription = await stt.transcribe_audio(audio_path, language=language_hint)
    except Exception as e:
        logger.error(f"Transcription failed: {e}")
        raise HTTPException(500, "Voice transcription failed. Please try again.")

    user_text = transcription["text"]
    detected_lang = transcription["language"]

    if not user_text.strip():
        raise HTTPException(422, "Could not detect speech in the audio. Please try again.")

    # Get or create session
    if session_id:
        session = await db.get(ChatSession, uuid.UUID(session_id))
        if not session:
            raise HTTPException(404, "Session not found")
    else:
        session = ChatSession(title=user_text[:60], language=detected_lang)
        db.add(session)
        await db.flush()

    # Load history
    result = await db.execute(
        select(Message)
        .where(Message.session_id == session.id)
        .order_by(Message.created_at)
        .limit(40)
    )
    history = [{"role": m.role.value, "content": m.content} for m in result.scalars().all()]

    # Save user voice message
    user_msg = Message(
        session_id=session.id,
        role=SenderRole.user,
        content=user_text,
        message_type=MessageType.voice,
        audio_url=audio_url,
        language_detected=detected_lang,
    )
    db.add(user_msg)
    await db.flush()

    # Generate LLM reply
    reply_text = await llm.generate_response(history, user_text)

    # Generate TTS response
    tts_url = None
    if generate_tts and reply_text:
        try:
            tts_path = await tts.synthesize(reply_text, language=detected_lang)
            tts_url = f"/api/audio/{Path(tts_path).name}" if tts_path else None
        except Exception as e:
            logger.warning(f"TTS failed: {e}")

    asst_msg = Message(
        session_id=session.id,
        role=SenderRole.assistant,
        content=reply_text,
        message_type=MessageType.voice,
        tts_url=tts_url,
        language_detected=detected_lang,
    )
    db.add(asst_msg)

    return ChatResponse(
        session_id=str(session.id),
        user_message=MessageResponse.model_validate(user_msg),
        assistant_message=MessageResponse.model_validate(asst_msg),
    )


# ─── Audio File Serving ──────────────────────────────────────

@router.get("/audio/{filename}")
async def serve_audio(filename: str):
    """Serve generated or uploaded audio files."""
    # Search in uploads and tts subdirectory
    for search_dir in [settings.upload_dir, f"{settings.upload_dir}/tts"]:
        path = Path(search_dir) / filename
        if path.exists():
            media_type = "audio/mpeg" if filename.endswith(".mp3") else "audio/wav"
            return FileResponse(str(path), media_type=media_type)
    raise HTTPException(404, "Audio file not found")


# ─── SSE Streaming ───────────────────────────────────────────

@router.get("/stream/{session_id}")
async def stream_chat(
    session_id: str,
    message: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Server-Sent Events streaming endpoint."""
    session = await db.get(ChatSession, uuid.UUID(session_id))
    if not session:
        raise HTTPException(404, "Session not found")

    result = await db.execute(
        select(Message)
        .where(Message.session_id == session.id)
        .order_by(Message.created_at)
        .limit(40)
    )
    history = [{"role": m.role.value, "content": m.content} for m in result.scalars().all()]

    async def event_generator():
        full_response = []
        async for token in llm.stream_response(history, message):
            full_response.append(token)
            yield f"data: {token}\n\n"
        # Save to DB after stream completes
        complete_text = "".join(full_response)
        async with db.begin():
            user_msg = Message(
                session_id=session.id, role=SenderRole.user,
                content=message, message_type=MessageType.text,
            )
            asst_msg = Message(
                session_id=session.id, role=SenderRole.assistant,
                content=complete_text, message_type=MessageType.text,
            )
            db.add(user_msg)
            db.add(asst_msg)
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
