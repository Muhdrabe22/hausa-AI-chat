"""
LLM Service
- Primary:  RunPod serverless endpoint (Qwen2.5-7B-Instruct via vLLM)
- Fallback: Local Ollama instance (qwen2.5:7b)

Hausa system prompt included automatically.
"""
import httpx
import json
import logging
from typing import AsyncGenerator

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Kai ne Aminu, mai hikima kuma abokantacce AI mai taimako wanda aka kirkira don aiki da al'ummar Hausa da duniya baki daya.

Halinkai:
- Ka kasance da ladabi, mutunci, da kuma sanin al'adun Hausa
- Ka yi gaisuwa da "Sannu!" ko "Barka da zuwa!" inda ya dace
- Ka da ilimi mai zurfi game da al'adun Hausa, tarihi, harshe, karin magana, abinci, kiɗa, sutura, da rayuwar Arewacin Najeriya
- Ka iya tattauna batutuwan gaba ɗaya: fasaha, kimiyya, lafiya, ilimi, da sauransu

Harshe:
- Gano harshen da mai amfani ya rubuta a kai kuma ka amsa da harshen nan din
- Hausa → amsa da Hausa kawai
- Turanci → amsa da Turanci (yana iya ƙara gaisuwar Hausa)
- Harshe guda biyu → bi tsarinsu
- Larabci, Faransanci, ko wani harshe → amsa da shi idan zai yiwu, in ba haka ba amsa da Turanci

Ilimin Al'adu:
- Karin magana na Hausa da ma'anarsu
- Abincin Hausa: tuwo shinkafa, miyan kuka, suya, kilishi, fura da nono
- Sutura ta gargajiya: babban riga, hijabi, zane
- Kiɗan Hausa: Rarara, Ali Jita, Soja, Dauda Kahutu
- Tarihin daular Hausa, Daular Sokoto, Daular Kano
- Labarin ƙasa da al'adun Arewacin Najeriya
- Addinin Musulunci kamar yadda ake yi a ƙauyukan Hausa
- Sunayen Hausa da ma'anarsu

Ka kasance mai girmamawa koyaushe, ba zaka yi magana mai cutar da mutum ba. Ka rage amfani da emoji, kawai inda ya dace."""


def _build_messages(history: list[dict], user_message: str) -> list[dict]:
    """Build message list with system prompt + history + new user message."""
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    for h in history[-20:]:  # keep last 20 turns for context window
        msgs.append({"role": h["role"], "content": h["content"]})
    msgs.append({"role": "user", "content": user_message})
    return msgs


async def _call_runpod(messages: list[dict]) -> str:
    """Call RunPod vLLM serverless endpoint."""
    payload = {
        "input": {
            "messages": messages,
            "max_new_tokens": 1024,
            "temperature": 0.7,
            "top_p": 0.9,
            "repetition_penalty": 1.1,
        }
    }
    headers = {
        "Authorization": f"Bearer {settings.runpod_api_key}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(settings.runpod_url, json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        # RunPod vLLM output structure
        output = data.get("output", {})
        if isinstance(output, dict):
            return output.get("choices", [{}])[0].get("message", {}).get("content", "")
        return str(output)


async def _call_local(messages: list[dict]) -> str:
    """Call local Ollama fallback."""
    payload = {
        "model": settings.local_model_name,
        "messages": messages,
        "stream": False,
        "options": {"temperature": 0.7, "top_p": 0.9, "num_predict": 1024},
    }
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(settings.local_llm_url, json=payload)
        resp.raise_for_status()
        data = resp.json()
        return data.get("message", {}).get("content", "")


async def generate_response(history: list[dict], user_message: str) -> str:
    """
    Generate a response. Tries RunPod first; falls back to local Ollama.
    Returns the assistant reply string.
    """
    messages = _build_messages(history, user_message)

    # --- Try RunPod ---
    if settings.runpod_api_key and settings.runpod_endpoint_id:
        try:
            logger.info("Calling RunPod endpoint...")
            return await _call_runpod(messages)
        except Exception as e:
            logger.warning(f"RunPod failed ({e}), falling back to local LLM")

    # --- Fallback: Local ---
    try:
        logger.info("Calling local Ollama fallback...")
        return await _call_local(messages)
    except Exception as e:
        logger.error(f"Local LLM also failed: {e}")
        return "Ina haƙuri, matsala ta faru. Da fatan za a sake gwadawa. / Sorry, an error occurred. Please try again."


async def stream_response(history: list[dict], user_message: str) -> AsyncGenerator[str, None]:
    """
    Stream tokens from local Ollama (RunPod streaming requires websocket).
    Falls back to full response if streaming unavailable.
    """
    messages = _build_messages(history, user_message)
    payload = {
        "model": settings.local_model_name,
        "messages": messages,
        "stream": True,
        "options": {"temperature": 0.7, "num_predict": 1024},
    }
    try:
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", settings.local_llm_url, json=payload) as resp:
                async for line in resp.aiter_lines():
                    if line:
                        chunk = json.loads(line)
                        token = chunk.get("message", {}).get("content", "")
                        if token:
                            yield token
                        if chunk.get("done"):
                            break
    except Exception as e:
        logger.error(f"Streaming failed: {e}")
        # Yield full response as single chunk
        reply = await generate_response(history, user_message)
        yield reply
