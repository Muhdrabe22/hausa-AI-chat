"""
Speech-to-Text Service
Uses faster-whisper (CTranslate2 optimized Whisper) for transcription.
Supports Hausa (ha) and auto-detection.
"""
import os
import logging
import tempfile
from pathlib import Path

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

_model = None


def _get_model():
    """Lazy-load Whisper model (downloads on first call)."""
    global _model
    if _model is None:
        try:
            from faster_whisper import WhisperModel
            logger.info(f"Loading Whisper model: {settings.whisper_model} on {settings.whisper_device}")
            _model = WhisperModel(
                settings.whisper_model,
                device=settings.whisper_device,
                compute_type="int8" if settings.whisper_device == "cpu" else "float16",
            )
            logger.info("Whisper model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            raise
    return _model


async def transcribe_audio(audio_path: str, language: str = None) -> dict:
    """
    Transcribe audio file to text.
    
    Args:
        audio_path: Path to audio file (wav, mp3, ogg, webm, m4a)
        language: ISO language code hint (e.g. 'ha' for Hausa, None for auto-detect)
    
    Returns:
        dict with 'text', 'language', 'confidence'
    """
    model = _get_model()

    transcribe_kwargs = {
        "beam_size": 5,
        "vad_filter": True,         # filter out silence
        "vad_parameters": {"min_silence_duration_ms": 500},
    }
    if language:
        transcribe_kwargs["language"] = language

    segments, info = model.transcribe(audio_path, **transcribe_kwargs)

    full_text = " ".join(seg.text.strip() for seg in segments).strip()
    detected_lang = info.language
    confidence = round(info.language_probability, 3)

    logger.info(f"Transcribed: lang={detected_lang} confidence={confidence} text={full_text[:80]}")

    return {
        "text": full_text,
        "language": detected_lang,
        "confidence": confidence,
    }


async def save_upload(file_bytes: bytes, filename: str) -> str:
    """Save uploaded audio to uploads directory. Returns file path."""
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    suffix = Path(filename).suffix or ".webm"
    with tempfile.NamedTemporaryFile(
        dir=upload_dir, suffix=suffix, delete=False
    ) as tmp:
        tmp.write(file_bytes)
        return tmp.name
