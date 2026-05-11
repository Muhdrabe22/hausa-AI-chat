from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    app_name: str = "Aminu AI"
    app_env: str = "development"
    secret_key: str = "change-me"
    allowed_origins: str = "http://localhost:3000"

    # Database
    database_url: str = "postgresql+asyncpg://aminu:password@localhost:5432/aminu_ai"
    database_url_sync: str = "postgresql://aminu:password@localhost:5432/aminu_ai"

    # RunPod
    runpod_api_key: str = ""
    runpod_endpoint_id: str = ""

    # Local LLM fallback
    local_llm_url: str = "http://localhost:11434/api/chat"
    local_model_name: str = "qwen2.5:7b"

    # Hugging Face
    hf_token: str = ""
    hf_model_id: str = "Qwen/Qwen2.5-7B-Instruct"

    # Whisper
    whisper_model: str = "base"
    whisper_device: str = "cpu"

    # TTS
    tts_model: str = "tts_models/en/ljspeech/tacotron2-DDC"
    tts_language: str = "ha"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Files
    upload_dir: str = "uploads"
    max_audio_size_mb: int = 10

    # WhatsApp (Meta Cloud API)
    whatsapp_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_verify_token: str = "aminu_ai_verify_2024"
    whatsapp_api_version: str = "v19.0"
    whatsapp_app_secret: str = ""       # for X-Hub-Signature-256 verification

    @property
    def whatsapp_api_url(self) -> str:
        return f"https://graph.facebook.com/{self.whatsapp_api_version}/{self.whatsapp_phone_number_id}/messages"

    @property
    def origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",")]

    @property
    def runpod_url(self) -> str:
        return f"https://api.runpod.ai/v2/{self.runpod_endpoint_id}/runsync"

    class Config:
        env_file = ".env"


@lru_cache
def get_settings() -> Settings:
    return Settings()
