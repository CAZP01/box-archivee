import os
import json
import logging
import mimetypes
import httpx
from typing import Dict, Any, Tuple
from app.config import settings

logger = logging.getLogger("uvicorn.error")

GROQ_BASE_URL = "https://api.groq.com/openai/v1"


async def transcribe_audio_groq(file_path: str) -> Tuple[str, list]:
    """
    Mengirim berkas audio lokal ke Groq Whisper API untuk ekstraksi transkrip
    mentah beserta segmen bertanda waktu (timestamps).
    """
    api_key = getattr(settings, "GROQ_API_KEY", None) or os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY tidak ditemukan di environment variables.")

    headers = {
        "Authorization": f"Bearer {api_key}"
    }

    mime_type, _ = mimetypes.guess_type(file_path)
    if not mime_type:
        mime_type = "audio/mpeg"

    async with httpx.AsyncClient(timeout=300.0) as client:
        with open(file_path, "rb") as audio_file:
            files = {
                "file": (os.path.basename(file_path), audio_file, mime_type)
            }
            data = {
                "model": "whisper-large-v3",
                "response_format": "verbose_json",
                "language": "id"
            }

            logger.info(f"[AI PIPELINE] Mengirim berkas {file_path} ({mime_type}) ke Groq Whisper API...")
            response = await client.post(
                f"{GROQ_BASE_URL}/audio/transcriptions",
                headers=headers,
                data=data,
                files=files
            )

    if response.status_code != 200:
        logger.error(f"[AI PIPELINE] Eror Transkripsi Groq: {response.text}")
        raise RuntimeError(f"Gagal memproses STT via Groq: {response.text}")

    res_json = response.json()
    transkrip_raw = res_json.get("text", "")
    
    segments = res_json.get("segments", [])
    transkrip_timestamped = [
        {
            "start": round(seg.get("start", 0), 2),
            "end": round(seg.get("end", 0), 2),
            "text": seg.get("text", "").strip()
        }
        for seg in segments
    ]

    logger.info(f"[AI PIPELINE] Transkripsi selesai. Karakter: {len(transkrip_raw)}, Segmen: {len(transkrip_timestamped)}")
    return transkrip_raw, transkrip_timestamped


async def generate_ai_summary(transkrip_text: str, topik: str) -> dict:
    """
    Mengirim teks transkrip ke LLM Groq (Llama-3.3-70b-versatile) untuk 
    menghasilkan ringkasan berformat JSON terstruktur.
    """
    api_key = getattr(settings, "GROQ_API_KEY", None) or os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY tidak ditemukan di environment variables.")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    system_prompt = """
        Anda adalah asisten AI analisis perkuliahan. Analisis transkrip perkuliahan berikut dan hasilkan JSON terstruktur dengan format berikut:
        {
          "course_name": "Nama mata kuliah yang paling sesuai berdasarkan topik dan isi transkrip (Contoh: Kecerdasan Buatan, Pemrograman Web, Sistem Terdistribusi, dll)",
          "ringkasan_eksekutif": "Penjelasan umum isi kuliah dalam 2-3 paragraf.",
          "poin_kunci": ["Poin penting 1", "Poin penting 2"],
          "istilah_kunci": [{"istilah": "Term", "definisi": "Penjelasan"}],
          "rekomendasi_belajar": ["Langkah tindak lanjut 1", "Langkah 2"]
        }
    
        Pastikan output HANYA berupa JSON valid tanpa teks pendukung lainnya.
        """
    
    truncated_transcript = transkrip_text[:40000] if len(transkrip_text) > 40000 else transkrip_text
    user_prompt = f"Topik Perkuliahan: {topik}\n\nTranskrip Lengkap:\n{truncated_transcript}"

    payload = {
        "model": "llama-3.3-70b-versatile", 
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.3,
        "max_tokens": 2048
    }

    async with httpx.AsyncClient(timeout=90.0) as client:
        logger.info("[AI PIPELINE] Mengirim transkrip ke Llama 3.3 70B untuk generasi ringkasan...")
        response = await client.post(
            f"{GROQ_BASE_URL}/chat/completions",
            headers=headers,
            json=payload
        )

    if response.status_code != 200:
        logger.error(f"[AI PIPELINE] Eror LLM Summary Groq: {response.text}")
        raise RuntimeError(f"Gagal menghasilkan ringkasan AI: {response.text}")

    res_json = response.json()
    content_str = res_json["choices"][0]["message"]["content"]

    clean_content = content_str.strip()
    if clean_content.startswith("```"):
        lines = clean_content.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        clean_content = "\n".join(lines).strip()

    try:
        ringkasan_json = json.loads(clean_content)
    except json.JSONDecodeError:
        logger.warning("[AI PIPELINE] Parsing JSON gagal, menggunakan fallback struktur ringkasan.")
        ringkasan_json = {
            "course_name": topik,
            "ringkasan_eksekutif": content_str,
            "poin_kunci": [],
            "istilah_kunci": [],
            "rekomendasi_belajar": []
        }

    logger.info("[AI PIPELINE] Ringkasan AI berhasil dibuat.")
    return ringkasan_json