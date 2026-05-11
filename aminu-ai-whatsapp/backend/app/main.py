from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import logging
import os

from app.core.config import get_settings
from app.db.base import create_tables
from app.api.chat import router as chat_router
from app.api.whatsapp.router import router as whatsapp_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("🌙 Aminu AI starting up...")
    os.makedirs(settings.upload_dir, exist_ok=True)
    os.makedirs(f"{settings.upload_dir}/tts", exist_ok=True)
    await create_tables()
    logger.info("✅ Database tables ready")
    yield
    # Shutdown
    logger.info("Aminu AI shutting down")


app = FastAPI(
    title="Aminu AI — Hausa Intelligent Assistant",
    description="Hausa-first AI chatbot with voice support. Powered by Qwen2.5 on RunPod.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(chat_router)
app.include_router(whatsapp_router)

# Serve uploaded audio files
if os.path.exists(settings.upload_dir):
    app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")


@app.get("/")
async def root():
    return {
        "name": "Aminu AI",
        "tagline": "Hausa Intelligent Assistant",
        "docs": "/docs",
        "health": "/api/health",
    }
