# AI Modules — Box Archive (Standalone)

**Penanggung Jawab:** M. Alan Daulay (`23106050016`)  
**Peran:** Pengembang AI (*Speech-to-Text, Summarization, Evaluasi WER, & RAG Chatbot*)

Folder ini menyimpan modul AI yang dikembangkan secara mandiri untuk proyek **Box Archive** dalam direktori terpisah agar **tidak mengganggu atau menimpa layanan backend/frontend yang sudah ter-deploy di Vercel** (`api/`, `app/`, `box-archive-frontend/`, `vercel.json`).

---

## Struktur Direktori

```text
ai-modules/
├── README.md                  # Dokumentasi utama modul AI standalone
├── ai_pipeline/               # Proses 3.0: Faster-Whisper STT, Gemini Summarizer 3 Segmen, & Evaluasi WER
│   ├── stt_processor.py       # Speech-to-Text Bahasa Indonesia (Faster-Whisper + VAD)
│   ├── summarizer.py          # Summarizer 3 segmen (LangChain + Gemini 2.5 Flash) + fallback NLP lokal
│   ├── main_pipeline.py       # Orkestrator CLI & penyimpanan atomik + hapus audio mentah pasca-arsip
│   ├── evaluate_wer.py        # Evaluasi akurasi WER, CER, dan RTF (NFR-07)
│   ├── requirements.txt
│   ├── .env.example
│   └── README.md
└── rag_chatbot/               # Proses 4: RAG Chatbot + ChromaDB + Guardrail Anti-Halusinasi
    ├── main.py                # Entrypoint FastAPI standalone (port 8001)
    ├── routers/chatbot.py     # Endpoint /api/v1/chatbot/{ingest,query,history}
    ├── schema/chatbot.py      # Skema Pydantic request/response
    ├── services/
    │   ├── rag_vectorstore.py # Chunking, Gemini Embeddings, & ChromaDB per lecture_id
    │   └── langchain_agent.py # RAG Agent + Guardrail 2 lapis + riwayat percakapan
    ├── requirements.txt
    ├── .env.example
    └── README.md
```

---

## Ringkasan Penggunaan Cepat

### 1. Menjalankan AI Pipeline (STT & Summarization)
```bash
cd ai-modules/ai_pipeline
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # isi GEMINI_API_KEY
python main_pipeline.py path/ke/audio.mp3 --session-id sesi-01 --keep-audio
```

### 2. Menjalankan RAG Chatbot Standalone
```bash
cd ai-modules/rag_chatbot
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # isi GEMINI_API_KEY
uvicorn main:app --reload --port 8001
```
Dokumentasi interaktif Swagger tersedia di `http://localhost:8001/docs`.
