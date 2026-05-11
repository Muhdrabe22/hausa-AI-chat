"""
Text-to-Speech Service
Uses Coqui TTS for voice synthesis.
Falls back to gTTS (Google) if local TTS fails — gTTS supports Hausa (ha).
"""
import os
import logging
import tempfile
import uuid
from pathlib import Path

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

_tts_engine = None


def _get_tts():
    global _tts_engine
    if _tts_engine is None:
        try:
            from TTS.api import TTS
            logger.info(f"Loading TTS model: {settings.tts_model}")
            _tts_engine = TTS(model_name=settings.tts_model, progress_bar=False)
            logger.info("TTS loaded successfully")
        except Exception as e:
            logger.warning(f"Coqui TTS unavailable ({e}), will use gTTS fallback")
            _tts_engine = "gtts"
    return _tts_engine


async def synthesize(text: str, language: str = "ha") -> str:
    """
    Convert text to speech. Returns path to generated WAV/MP3 file.
    
    Args:
        text: Text to synthesize
        language: Language code ('ha' for Hausa, 'en' for English)
    
    Returns:
        str: Path to audio file
    """
    tts_dir = Path(settings.upload_dir) / "tts"
    tts_dir.mkdir(parents=True, exist_ok=True)
    out_path = str(tts_dir / f"{uuid.uuid4()}.wav")

    engine = _get_tts()

    # --- Coqui TTS ---
    if engine != "gtts":
        try:
            engine.tts_to_file(text=text, file_path=out_path)
            logger.info(f"TTS generated: {out_path}")
            return out_path
        except Exception as e:
            logger.warning(f"Coqui TTS synthesis failed ({e}), falling back to gTTS")

    # --- gTTS fallback (supports Hausa) ---
    try:
        from gtts import gTTS
        mp3_path = out_path.replace(".wav", ".mp3")
        tts = gTTS(text=text, lang=language if language in ["ha", "en", "ar", "fr"] else "en")
        tts.save(mp3_path)
        logger.info(f"gTTS generated: {mp3_path}")
        return mp3_path
    except Exception as e:
        logger.error(f"gTTS also failed: {e}")
        return ""
