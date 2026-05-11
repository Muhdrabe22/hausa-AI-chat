"""
Vision Service
Describes images sent by WhatsApp users using Qwen2-VL (multimodal).
Falls back to a simple caption if the model is unavailable.

For RunPod: you can add a separate vision endpoint, or include
Qwen2-VL in the same handler by switching on message type.
For local dev: uses Hugging Face transformers pipeline.
"""
import httpx
import base64
import logging
from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

VISION_PROMPT = """You are Aminu AI. Describe this image clearly and helpfully.
- If it contains Hausa text, read it aloud in your description.
- If it contains food, identify it (especially Hausa/Nigerian dishes).
- If it contains a person, describe what they are doing.
- Respond in the same language the user has been using (Hausa or English).
- Keep it under 3 sentences unless detail is needed.
"""


async def describe_image(image_bytes: bytes, mime_type: str = "image/jpeg", user_lang: str = "ha") -> str:
    """
    Send image to Qwen2-VL via RunPod or HF Inference API.
    Returns a text description.
    """
    b64 = base64.b64encode(image_bytes).decode("utf-8")

    # --- Try RunPod vision endpoint (if configured) ---
    if settings.runpod_api_key and settings.runpod_endpoint_id:
        try:
            return await _call_runpod_vision(b64, mime_type, user_lang)
        except Exception as e:
            logger.warning(f"RunPod vision failed: {e}")

    # --- Fallback: HF Inference API (Qwen2-VL-7B-Instruct) ---
    if settings.hf_token:
        try:
            return await _call_hf_vision(b64, mime_type, user_lang)
        except Exception as e:
            logger.warning(f"HF vision failed: {e}")

    return "Na karɓi hoton amma ba zan iya bayyana shi a yanzu ba. / I received your image but can't describe it right now."


async def _call_runpod_vision(b64: str, mime_type: str, lang: str) -> str:
    """Call RunPod vision endpoint (Qwen2-VL handler)."""
    lang_instruction = "Reply in Hausa." if lang == "ha" else "Reply in English."
    payload = {
        "input": {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                        {"type": "text", "text": VISION_PROMPT + "\n" + lang_instruction},
                    ],
                }
            ],
            "max_new_tokens": 300,
        }
    }
    headers = {
        "Authorization": f"Bearer {settings.runpod_api_key}",
        "Content-Type": "application/json",
    }
    # Use a separate vision endpoint ID if you have one, else reuse main
    vision_url = settings.runpod_url
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(vision_url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        return data.get("output", {}).get("choices", [{}])[0].get("message", {}).get("content", "")


async def _call_hf_vision(b64: str, mime_type: str, lang: str) -> str:
    """Call Hugging Face Inference API for Qwen2-VL."""
    lang_instruction = "Reply in Hausa (Hausa language)." if lang == "ha" else "Reply in English."
    url = "https://api-inference.huggingface.co/models/Qwen/Qwen2-VL-7B-Instruct"
    headers = {"Authorization": f"Bearer {settings.hf_token}"}
    payload = {
        "inputs": {
            "image": b64,
            "question": VISION_PROMPT + "\n" + lang_instruction,
        }
    }
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, list):
            return data[0].get("generated_text", "")
        return data.get("generated_text", "")
