# Standalone Modules — Face Recognition & Adaptive Content Agent

**Pengembang:** Galih Fathurahman Ardiansyah (`23106050057`)  
**Proyek:** Box Archive — Capstone Project Software Engineering

Folder ini berisi **dua modul mandiri** yang dikembangkan sesuai pembagian peran proposal Capstone dan disimpan terpisah dari folder aplikasi utama (`api/`, `app/`, `box-archive-frontend/`) agar **tidak mengganggu proses build & deployment Vercel**.

---

## Struktur Modul

```text
standalone-modules/
├── README.md
├── face_recognition/          # FR-01 – FR-03: Deteksi Wajah Dosen Real-Time (SFace 128-dim + YuNet)
│   ├── embedder.py            # Dual-backend DeepFace / Native OpenCV YuNet + SFace (128-dim)
│   ├── repository.py          # Hybrid Supabase (`public.face_embeddings`) + Offline Lokal JSON
│   ├── state_tracker.py       # Debouncing (3/3), Grace Period auto-OFF, & Validasi Jadwal
│   ├── backend_trigger.py     # Trigger HTTP POST `/api/v1/iot/room-status` + simulasi offline
│   ├── web_dashboard.py       # Live Web Dashboard (`http://127.0.0.1:8090`) & Registrasi 1-Klik
│   ├── register_face.py       # CLI registrasi foto selfie / webcam & `--prepare-models`
│   ├── run_pipeline.py        # Entrypoint utama real-time kamera & uji foto statis
│   └── tests/                 # 7 unit & integration tests (pytest)
└── adaptive_content/          # FR-06 – FR-08: Rekomendasi Materi Adaptif Berbasis Presensi
    ├── services/adaptive_content_agent.py  # Gemini API (LangChain/GenAI) + Disk Cache + Multi-Key + Fallback
    ├── routers/archives.py                 # Endpoint FastAPI `/api/v1/archives/adaptive-content` & utilitas
    ├── schema/archive.py                   # Skema Pydantic backward-compatible
    ├── storage/archives/                   # Data seed demo (`L-101`, `L-103`, `L-105`)
    └── tests/                              # 12 unit & integration tests (pytest)
```

---

## Cara Menjalankan Masing-Masing Modul

### 1. Face Recognition Pipeline (`standalone-modules/face_recognition/`)
```powershell
# 1. (Sekali saja sebelum demo) Unduh bobot ONNX YuNet & SFace (~38 MB) agar siap 100% offline
python standalone-modules/face_recognition/register_face.py --prepare-models

# 2. Jalankan Live Web Dashboard (buka http://127.0.0.1:8090 di Chrome/Edge)
python standalone-modules/face_recognition/run_pipeline.py --camera 0
```
Lihat panduan lengkap di [face_recognition/README.md](./face_recognition/README.md).

### 2. Adaptive Content Agent (`standalone-modules/adaptive_content/`)
```powershell
# 1. Salin .env.example menjadi .env di dalam standalone-modules/adaptive_content/ dan isi GEMINI_API_KEY
# 2. Pre-generate cache materi Hadir & Absen untuk seluruh sesi demo (0 token saat diakses berulang)
python standalone-modules/adaptive_content/services/adaptive_content_agent.py --pregenerate-all

# 3. Cek kesiapan cache
python standalone-modules/adaptive_content/services/adaptive_content_agent.py --status
```
Lihat panduan lengkap di [adaptive_content/README.md](./adaptive_content/README.md).

---

## Verifikasi Automated Tests (Total 19 Tests)
```powershell
python -m pytest standalone-modules/face_recognition/tests/ standalone-modules/adaptive_content/tests/ -v
```
