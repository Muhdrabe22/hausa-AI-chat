from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from uuid import UUID
from enum import Enum


class MessageType(str, Enum):
    text = "text"
    voice = "voice"


class SenderRole(str, Enum):
    user = "user"
    assistant = "assistant"


# ─── Session ─────────────────────────────────────────────────

class SessionCreate(BaseModel):
    title: Optional[str] = None
    language: str = "ha"


class SessionResponse(BaseModel):
    id: UUID
    title: Optional[str]
    language: str
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Message ─────────────────────────────────────────────────

class MessageCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=4000)
    message_type: MessageType = MessageType.text


class MessageResponse(BaseModel):
    id: UUID
    session_id: UUID
    role: SenderRole
    content: str
    message_type: MessageType
    audio_url: Optional[str] = None
    tts_url: Optional[str] = None
    language_detected: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ─── Chat ─────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    session_id: Optional[str] = None   # None = create new session
    message: str = Field(..., min_length=1, max_length=4000)
    generate_tts: bool = False          # return audio for assistant reply


class ChatResponse(BaseModel):
    session_id: str
    user_message: MessageResponse
    assistant_message: MessageResponse


# ─── Voice ───────────────────────────────────────────────────

class VoiceTranscribeResponse(BaseModel):
    text: str
    language: str
    confidence: float
    session_id: Optional[str] = None


# ─── Health ──────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    version: str = "1.0.0"
    llm_backend: str
    whisper_model: str
