# 🌙 Aminu AI — Hausa Intelligent Assistant

A full-stack, production-grade Hausa AI chatbot with voice support.

```
Stack:  Python · FastAPI · Next.js · PostgreSQL · Qwen2.5-7B · Hugging Face · RunPod · Whisper STT · Coqui TTS
```

---

## Architecture Overview

```
Browser (Next.js 14)
    │
    ├── Text message  ──► POST /api/chat  ──► LLM Service
    │                                              │
    └── Voice message ──► POST /api/voice          ├── RunPod (primary, GPU)
             │                │                    └── Ollama local (fallback)
             │         Whisper STT
             │         (transcribe audio)
             │
             └── TTS reply ◄── Coqui TTS / gTTS

FastAPI ──► PostgreSQL  (sessions + messages)
       ──► Redis        (optional caching)
```

---

## Project Structure

```
aminu-ai/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app entry point
│   │   ├── api/chat.py          # All API routes
│   │   ├── core/
│   │   │   ├── config.py        # Settings (pydantic-settings)
│   │   │   └── schemas.py       # Pydantic request/response models
│   │   ├── db/base.py           # SQLAlchemy async engine + Base
│   │   ├── models/chat.py       # ORM models (Session, Message)
│   │   └── services/
│   │       ├── llm.py           # RunPod + Ollama LLM service
│   │       ├── stt.py           # Whisper speech-to-text
│   │       └── tts.py           # Coqui / gTTS text-to-speech
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── app/
│   │   ├── layout.tsx
│   │   ├── page.tsx             # Main chat UI
│   │   └── globals.css
│   ├── components/
│   │   ├── ChatMessage.tsx      # Message bubble
│   │   ├── VoiceButton.tsx      # Mic record/stop UI
│   │   └── AudioPlayer.tsx      # TTS audio playback
│   ├── lib/
│   │   ├── api.ts               # Axios API client
│   │   └── useVoiceRecorder.ts  # MediaRecorder hook
│   └── .env.example
├── deployment/
│   ├── runpod_handler.py        # RunPod serverless handler
│   └── Dockerfile.runpod        # RunPod GPU Docker image
└── docker-compose.yml
```

---

## Quick Start (Local Development)

### 1. Prerequisites
- Docker & Docker Compose
- Node.js 20+
- Python 3.11+

### 2. Clone and configure

```bash
git clone <your-repo>
cd aminu-ai

# Backend env
cp backend/.env.example backend/.env
# Edit backend/.env — add your RunPod keys, HF token, etc.

# Frontend env
cp frontend/.env.example frontend/.env.local
```

### 3. Start with Docker Compose

```bash
docker-compose up --build
```

This starts:
- PostgreSQL on port 5432
- Redis on port 6379
- FastAPI backend on http://localhost:8000
- Next.js frontend on http://localhost:3000
- Ollama (local LLM fallback) on port 11434

### 4. Pull the local model (fallback)

```bash
docker-compose exec ollama ollama pull qwen2.5:7b
```

### 5. Open the app

http://localhost:3000

---

## RunPod GPU Deployment

### Step 1 — Build the RunPod Docker image

```bash
cd deployment

# Build (pre-downloads Qwen2.5-7B into the image)
docker build \
  --build-arg HF_TOKEN=hf_your_token \
  -f Dockerfile.runpod \
  -t yourdockerhub/aminu-runpod:latest .

docker push yourdockerhub/aminu-runpod:latest
```

### Step 2 — Create RunPod Serverless Endpoint

1. Go to https://runpod.io → **Serverless** → **New Endpoint**
2. Select your Docker image: `yourdockerhub/aminu-runpod:latest`
3. GPU: **RTX 4090** (24GB VRAM) — recommended for Qwen2.5-7B
4. Min workers: 0 (scales to zero when idle, saves cost)
5. Max workers: 3
6. Copy the **Endpoint ID**

### Step 3 — Configure backend

In `backend/.env`:

```env
RUNPOD_API_KEY=your_runpod_api_key
RUNPOD_ENDPOINT_ID=your_endpoint_id
```

The backend will now route all LLM requests to RunPod, with local Ollama as fallback.

---

## API Reference

### Text Chat
```http
POST /api/chat
Content-Type: application/json

{
  "message": "Sannu! Yaya kake?",
  "session_id": null,          // null = create new session
  "generate_tts": true         // return audio URL for reply
}
```

### Voice Message
```http
POST /api/voice
Content-Type: multipart/form-data

audio:         <audio file — webm, wav, mp3, ogg, m4a>
session_id:    <optional>
language_hint: ha              // 'ha', 'en', or omit for auto-detect
generate_tts:  true
```

### Stream (SSE)
```http
GET /api/stream/{session_id}?message=Sannu
Accept: text/event-stream
```

### List sessions
```http
GET /api/sessions
```

### Health check
```http
GET /api/health
```

---

## Voice Features

| Feature           | Technology              | Notes                              |
|-------------------|-------------------------|------------------------------------|
| Speech-to-Text    | faster-whisper (Whisper)| Hausa + auto language detection    |
| Text-to-Speech    | Coqui TTS → gTTS        | gTTS supports Hausa (lang='ha')    |
| Recording         | Web MediaRecorder API   | webm/opus in browser               |
| Playback          | HTML5 Audio             | Custom waveform player in UI       |

---

## Environment Variables

| Variable             | Description                            | Default              |
|----------------------|----------------------------------------|----------------------|
| DATABASE_URL         | PostgreSQL async URL                   | (required)           |
| RUNPOD_API_KEY       | RunPod API key                         | (optional)           |
| RUNPOD_ENDPOINT_ID   | RunPod endpoint ID                     | (optional)           |
| LOCAL_LLM_URL        | Ollama URL for fallback                | localhost:11434      |
| HF_TOKEN             | Hugging Face token                     | (optional)           |
| WHISPER_MODEL        | base / small / medium / large-v3       | base                 |
| WHISPER_DEVICE       | cpu / cuda                             | cpu                  |
| SECRET_KEY           | JWT/cookie secret                      | (required in prod)   |
| ALLOWED_ORIGINS      | CORS origins (comma-separated)         | localhost:3000       |

---

## Hausa Language Support

- Qwen2.5-7B has good multilingual capability including Hausa
- Whisper supports Hausa transcription (use `language_hint=ha`)
- gTTS supports Hausa TTS (`lang='ha'`)
- The system prompt is written in Hausa to prime the model

For better Hausa performance, consider fine-tuning Qwen2.5 on a Hausa corpus
from Hugging Face datasets: `search "hausa" on hf.co/datasets`

---

## Cost Estimate (RunPod)

| GPU          | Price/hr  | Inference speed  | Use case          |
|--------------|-----------|------------------|-------------------|
| RTX 4090     | ~$0.44/hr | ~50 tok/s        | Recommended       |
| RTX 3090     | ~$0.34/hr | ~35 tok/s        | Budget option     |
| A100 80GB    | ~$1.64/hr | ~90 tok/s        | High traffic      |

With **min workers = 0**, you only pay when someone is chatting.
Idle cost = $0.

---

## Built with ❤️ for the Hausa community
# hausa-AI-chat
