# Box Archive — Face Recognition Pipeline (`SFace` 128-dim + `YuNet`)

**Penanggung Jawab:** Galih Fathurahman Ardiansyah (`23106050057`)  
**Peran Proposal:** *Face Recognition Pipeline (DeepFace & OpenCV) untuk deteksi wajah dosen secara real-time (FR-01 – FR-03)*

Modul ini mendeteksi dan memverifikasi wajah **dosen** secara *real-time* menggunakan model **`SFace` (128 dimensi)** dan detektor **`YuNet`**, terintegrasi dengan skema Supabase `public.face_embeddings` (`supabase/schema/09_face_recognition.sql`) serta mengirim sinyal otomatis ke Backend FastAPI (`POST /api/v1/iot/room-status`) untuk menyalakan/mematikan AC, Lampu, Proyektor, dan perekaman audio kelas.

---

## Fitur Utama
1. **Dual-Backend SFace 128-dim (`embedder.py`):**
   - Otomatis memakai **`DeepFace`** (`model_name="SFace"`, `detector_backend="yunet"`) bila terpasang.
   - Jika `deepface` belum terpasang (mis. Python 3.13 tanpa TensorFlow), otomatis beralih ke **`cv2.FaceDetectorYN` + `cv2.FaceRecognizerSF`** bawaan OpenCV dengan bobot ONNX resmi OpenCV Zoo yang identik (~38 MB, 128 dimensi, sangat cepat di CPU laptop).
2. **Penyimpanan Hybrid Supabase + Offline Lokal (`repository.py`):**
   - Kompatibel langsung dengan tabel `public.face_embeddings (VECTOR(128))`, `dosen`, `ruangan`, `jadwal_kuliah`, dan `pertemuan_kuliah`.
   - Otomatis menyimpan *offline mirror* & mendukung mode lokal penuh (`FACE_STORAGE_MODE=local`) agar **100% aman saat demo pameran kampus** meski Wi-Fi putus.
3. **Kestabilan Trigger Kelas (`state_tracker.py` & `backend_trigger.py`):**
   - *Debouncing* (`CONFIRM_FRAMES=3`) mencegah salah picu dari 1 frame acak.
   - *Grace period* (`GRACE_PERIOD_SECONDS=15`) menjaga kelas tetap aktif saat dosen menunduk/keluar kamera sebentar.
   - Mengirim `POST /api/v1/iot/room-status` sesuai skema `RoomStatusUpdate` (`room_id`, `lecture_id`, `is_active`, `lecturer_detected`), dengan simulasi lokal otomatis bila server backend belum menyala.
4. **Live Web Dashboard (`web_dashboard.py` — `http://127.0.0.1:8090`):**
   - Tampilan live webcam dengan kotak deteksi (`MATCH` hijau / `UNKNOWN` merah), status perangkat IoT, log trigger backend, dan **tombol registrasi 1-klik** (ambil langsung dari webcam atau upload foto selfie `.jpg`/`.png`).

---

## Cara Cepat Menjalankan Demo (Siap Pameran Kampus)

### 1. Unduh Bobot Model Sekali Sebelum Pameran (~38 MB, setelah itu 100% Offline)
```powershell
python face_recognition/register_face.py --prepare-models
```

### 2. Jalankan Live Web Dashboard
```powershell
python face_recognition/run_pipeline.py
```
Buka browser Chrome/Edge ke **`http://127.0.0.1:8090`**:
- Daftarkan wajah **Dosen A** (mis. wajah Anda, sesi `L-101`) dan **Dosen B** (mis. wajah teman, sesi `L-103`) cukup pakai **1 foto selfie** lewat tombol **Upload Foto Selfie** atau **Ambil dari Webcam**.
- Arahkan wajah ke webcam:
  - Wajah terdaftar → kotak **hijau** → setelah 3 siklus konfirmasi, status berubah **KELAS AKTIF** dan perangkat (`AC`, `Lampu`, `Proyektor`, `Rekam Audio`) otomatis menyala **ON**.
  - Wajah orang lain yang tidak terdaftar → kotak **merah (`UNKNOWN`)** dan diabaikan.

### 3. Alternatif Registrasi & Uji via CLI
```powershell
# Daftar dari 1 foto selfie
python face_recognition/register_face.py --id-dosen dosen-01 --name "Dr. Siti Aminah" --lecture-id L-101 --image selfie_dosen1.jpg

# Daftar dosen kedua (orang berbeda)
python face_recognition/register_face.py --id-dosen dosen-02 --name "Dr. Rina Wulandari" --lecture-id L-103 --image selfie_dosen2.jpg

# Lihat daftar dosen terdaftar
python face_recognition/register_face.py --list

# Uji pengenalan pada 1 file foto tanpa webcam
python face_recognition/run_pipeline.py --image foto_uji.jpg
```

### 4. Koneksi ke Supabase (Opsional)
Salin `face_recognition/.env.example` menjadi `face_recognition/.env` lalu isi `SUPABASE_URL` dan `SUPABASE_SERVICE_ROLE_KEY` dari tim database. Gunakan `--list-supabase-dosen` untuk melihat UUID `id_dosen` resmi di Supabase sebelum mendaftarkan wajah ke tabel `public.face_embeddings`.
