# Adaptive Content Agent (FR-06 – FR-08)

**Penanggung Jawab:** Galih Fathurahman Ardiansyah (`23106050057`)

Modul mandiri untuk **distribusi materi pembelajaran adaptif berbasis kehadiran mahasiswa**:
- **Mahasiswa Hadir (`is_present=True`)** → `advanced_recommendation` (pendalaman konsep, studi kasus industri, tantangan latihan lanjutan).
- **Mahasiswa Absen (`is_present=False`)** → `foundational_support` (konsep prasyarat, istilah inti, panduan kejar ketertinggalan).

## Fitur Utama
- **Gemini API + LangChain (`ChatGoogleGenerativeAI` / `google-genai`):** output terstruktur Pydantic dengan *auto-fallback model* (`gemini-3.5-flash-lite` → `gemini-flash-latest` → `gemini-2.5-flash`).
- **Persistent Disk Caching (`storage/adaptive_cache/`):** cache per `(lecture_id, is_present)` + *content fingerprint* sehingga akses berulang saat demo memakai **0 token** (~0.01 detik).
- **Rotasi Multi-Key (`GEMINI_API_KEYS`):** otomatis berpindah ke API key cadangan bila terkena HTTP `429` / limit kuota.
- **Smart Local NLP Fallback:** menyusun materi adaptif langsung dari transkrip & ringkasan kuliah apabila API key belum diisi atau koneksi offline, tanpa menimpa cache Gemini yang sudah ada.
- **Tautan Referensi Terverifikasi:** URL pencarian akademik dibentuk secara deterministik (Google Scholar, Wikipedia ID, MDN, Python Docs) sehingga tidak ada *broken link*.

## Cara Menjalankan
1. Salin `.env.example` menjadi `.env` di folder ini lalu isi `GEMINI_API_KEY` (opsional: `GEMINI_API_KEYS="key1,key2"`).
2. Jalankan via CLI:
   ```powershell
   # Generate & cache 1 sesi (Hadir & Absen)
   python services/adaptive_content_agent.py --lecture-id L-101

   # Pre-generate seluruh sesi demo (L-101, L-103, L-105)
   python services/adaptive_content_agent.py --pregenerate-all

   # Cek status cache
   python services/adaptive_content_agent.py --status
   ```
3. Jalankan automated test:
   ```powershell
   python -m pytest tests/test_adaptive_content_agent.py -v
   ```
