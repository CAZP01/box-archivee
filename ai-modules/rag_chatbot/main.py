"""
Entrypoint FastAPI standalone untuk modul RAG Chatbot Box Archive.
Dijalankan terpisah dari `app/main.py` agar tidak mengganggu deployment produksi Vercel.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

try:
    from routers.chatbot import router as chatbot_router
except ImportError:
    from .routers.chatbot import router as chatbot_router

app = FastAPI(
    title="Box Archive — RAG Chatbot Service (Standalone)",
    version="1.0.0",
    description="Layanan RAG Chatbot berbasis LangChain, Gemini 2.5 Flash, dan ChromaDB dengan Guardrail Anti-Halusinasi.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chatbot_router)


@app.get("/", tags=["Health Check"])
async def health_check():
    return {
        "service": "Box Archive RAG Chatbot (Standalone)",
        "status": "online",
    }
