# RAG Chatbot Service (ChromaDB + LangChain + Gemini 2.5 Flash)

**Penanggung Jawab:** M. Alan Daulay (`23106050016`)

Modul layanan tanya-jawab kontekstual berbasis **Retrieval-Augmented Generation (RAG)** dengan **ChromaDB** dan **Guardrail Anti-Halusinasi 2 Lapis** (sesuai NFR Reliability & NFR-10 Proposal Capstone Box Archive).

## Fitur Utama
- **Isolasi Konteks per Sesi (`lecture_id`)**: Pencarian vektor dibatasi hanya pada potongan transkrip/ringkasan sesi pertemuan terkait.
- **Guardrail Anti-Halusinasi 2 Lapis**: Mengembalikan pesan baku `"Maaf, informasi ini tidak terdapat dalam rekaman kelas hari ini"` bila pertanyaan berada di luar konteks rekaman kelas.
- **Riwayat Percakapan per Mahasiswa**: Mendukung pertanyaan lanjutan (*follow-up*) dan manajemen riwayat per `(lecture_id, student_id)`.

## Endpoint API
| Method | Endpoint | Deskripsi |
|---|---|---|
| `GET` | `/` | Health check service |
| `POST` | `/api/v1/chatbot/ingest` | Indeks transkrip & ringkasan sesi kelas ke ChromaDB |
| `POST` | `/api/v1/chatbot/query` | Tanya jawab RAG dengan guardrail anti-halusinasi |
| `GET` | `/api/v1/chatbot/history/{lecture_id}/{student_id}` | Ambil riwayat chat mahasiswa |
| `DELETE` | `/api/v1/chatbot/history/{lecture_id}/{student_id}` | Hapus riwayat chat mahasiswa |

## Cara Menjalankan (Standalone)
```bash
cd ai-modules/rag_chatbot
python -m venv venv
source venv/bin/activate  # Windows: .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env      # isi GEMINI_API_KEY
uvicorn main:app --reload --port 8001
```
