"""
CLI Registrasi & Manajemen Wajah Dosen Box Archive (SFace 128-dim).

Mendukung:
1. Registrasi dari 1 atau beberapa foto selfie (`.jpg`/`.png`/`.webp`):
   python face_recognition/register_face.py --id-dosen dosen-01 --name "Dr. Siti Aminah" --lecture-id L-101 --image selfie.jpg
2. Registrasi langsung capture dari webcam:
   python face_recognition/register_face.py --id-dosen dosen-01 --name "Dr. Siti Aminah" --lecture-id L-101 --webcam
3. Pre-download model YuNet & SFace (~38 MB) sebelum pameran (100% offline):
   python face_recognition/register_face.py --prepare-models
4. Cek daftar wajah terdaftar & daftar dosen Supabase:
   python face_recognition/register_face.py --list
   python face_recognition/register_face.py --list-supabase-dosen
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

import cv2

MODULE_DIR = Path(__file__).resolve().parent
if str(MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(MODULE_DIR))

from config import load_config
from embedder import SFaceEmbedder, load_image_bgr
from repository import HybridFaceRepository

LOGGER = logging.getLogger(__name__)
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def _capture_from_webcam(camera_source: int | str, samples: int = 1) -> list:
    """Ambil 1 atau beberapa frame dari webcam dengan jeda countdown di terminal."""
    cap = (
        cv2.VideoCapture(camera_source, cv2.CAP_DSHOW)
        if isinstance(camera_source, int) and sys.platform.startswith("win")
        else cv2.VideoCapture(camera_source)
    )
    if not cap.isOpened():
        raise RuntimeError(f"Kamera ({camera_source}) tidak dapat dibuka.")

    frames = []
    try:
        # Warm-up exposure kamera
        for _ in range(10):
            cap.read()
            time.sleep(0.05)

        for idx in range(1, max(1, samples) + 1):
            print(f"\n[Sampel {idx}/{samples}] Arahkan wajah menghadap kamera...")
            for sec in (3, 2, 1):
                print(f"  Mengambil foto dalam {sec}...")
                end_t = time.monotonic() + 0.7
                while time.monotonic() < end_t:
                    cap.read()
                    time.sleep(0.03)
            ok, frame = cap.read()
            if not ok or frame is None:
                raise RuntimeError("Gagal menangkap frame dari kamera.")
            frames.append(frame.copy())
            print(f"  [OK] Sampel {idx} tertangkap!")
    finally:
        cap.release()

    return frames


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Box Archive — CLI Registrasi Wajah Dosen (SFace 128-dim)"
    )
    parser.add_argument(
        "--prepare-models",
        action="store_true",
        help="Unduh bobot model YuNet & SFace ke folder lokal agar siap jalan 100% offline.",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Tampilkan seluruh wajah dosen yang aktif saat ini (Supabase/Lokal).",
    )
    parser.add_argument(
        "--list-supabase-dosen",
        action="store_true",
        help="Tampilkan daftar UUID dosen di tabel `public.dosen` Supabase.",
    )
    parser.add_argument(
        "--delete",
        type=str,
        default=None,
        help="Hapus satu sampel wajah berdasarkan `id_face`.",
    )
    parser.add_argument(
        "--id-dosen",
        type=str,
        default="",
        help="ID dosen (UUID Supabase jika ingin sinkron ke `face_embeddings`, atau mis. 'dosen-01' untuk lokal).",
    )
    parser.add_argument(
        "--name",
        type=str,
        default="",
        help="Nama tampilan dosen (mis. 'Dr. Siti Aminah').",
    )
    parser.add_argument(
        "--label",
        type=str,
        default="depan",
        help="Label sampel foto (default: 'depan').",
    )
    parser.add_argument(
        "--room-id",
        type=str,
        default="",
        help="Kode ruangan opsional untuk pemetaan demo (mis. 'R-301').",
    )
    parser.add_argument(
        "--lecture-id",
        type=str,
        default="",
        help="ID sesi/pertemuan opsional untuk pemetaan demo (mis. 'L-101').",
    )
    parser.add_argument(
        "--image",
        type=Path,
        nargs="+",
        default=None,
        help="Satu atau lebih file foto selfie dosen (.jpg/.png/.webp).",
    )
    parser.add_argument(
        "--dir",
        type=Path,
        default=None,
        help="Folder berisi foto-foto wajah untuk 1 dosen yang sama.",
    )
    parser.add_argument(
        "--webcam",
        action="store_true",
        help="Ambil foto registrasi langsung dari webcam.",
    )
    parser.add_argument(
        "--samples",
        type=int,
        default=1,
        help="Jumlah foto yang diambil saat mode --webcam (default: 1).",
    )
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="Simpan hanya ke storage lokal JSON tanpa sinkron ke Supabase.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    cfg = load_config()
    storage_mode = "local" if args.local_only else cfg.storage_mode
    repo = HybridFaceRepository(
        storage_mode=storage_mode,
        storage_dir=cfg.storage_dir,
        supabase_url=cfg.supabase_url,
        supabase_key=cfg.supabase_key,
        model_name=cfg.model_name,
    )
    embedder = SFaceEmbedder(
        engine=cfg.engine,
        models_dir=cfg.models_dir,
        min_face_confidence=cfg.min_face_confidence,
        min_face_size_px=cfg.min_face_size_px,
        model_name=cfg.model_name,
        detector_backend=cfg.detector_backend,
    )

    if args.prepare_models:
        info = embedder.ensure_models_ready()
        print("[OK] Model Face Recognition siap offline:")
        for key, val in info.items():
            print(f"  - {key}: {val}")
        return 0

    if args.list_supabase_dosen:
        lecturers = repo.list_supabase_lecturers()
        if not lecturers:
            print(
                "Tidak ada data dosen dari Supabase (cek SUPABASE_URL & SUPABASE_SERVICE_ROLE_KEY)."
            )
            return 0
        print(f"{'ID_DOSEN (UUID)':<38} {'NIDN':<14} {'NAMA DOSEN'}")
        print("-" * 76)
        for item in lecturers:
            print(f"{item['id_dosen']:<38} {item['nidn']:<14} {item['nama_dosen']}")
        return 0

    if args.delete:
        ok = repo.delete_face(args.delete)
        print(
            f"[OK] id_face='{args.delete}' berhasil dihapus."
            if ok
            else f"[INFO] id_face='{args.delete}' tidak ditemukan."
        )
        return 0

    if args.list:
        faces = repo.load_active_faces()
        print(f"Sumber data: {repo.last_load_source} | Total sampel aktif: {len(faces)}")
        if not faces:
            print("Belum ada wajah dosen yang terdaftar.")
            return 0
        print(f"{'ID_FACE':<38} {'ID_DOSEN':<16} {'SESI':<8} {'LABEL':<12} {'NAMA DOSEN'}")
        print("-" * 96)
        for f in faces:
            print(
                f"{f.id_face:<38} {f.id_dosen[:15]:<16} {(f.lecture_id or '-'):<8} "
                f"{f.label[:11]:<12} {f.display_name}"
            )
        return 0

    # Kumpulkan frame registrasi dari --image, --dir, atau --webcam
    frames_with_labels: list[tuple[object, str]] = []
    if args.image:
        for idx, img_path in enumerate(args.image, start=1):
            frame = load_image_bgr(img_path)
            lbl = args.label if len(args.image) == 1 else f"{args.label}_{idx}"
            frames_with_labels.append((frame, lbl))

    if args.dir:
        folder = args.dir.expanduser().resolve()
        if not folder.is_dir():
            print(f"[ERROR] Folder tidak ditemukan: {folder}")
            return 1
        img_files = sorted(
            p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
        )
        if not img_files:
            print(f"[ERROR] Tidak ada file foto (.jpg/.png/.webp) di {folder}")
            return 1
        for idx, img_path in enumerate(img_files, start=1):
            frames_with_labels.append((load_image_bgr(img_path), f"{args.label}_{idx}"))

    if args.webcam:
        captured = _capture_from_webcam(cfg.resolved_camera_source(), samples=args.samples)
        for idx, frame in enumerate(captured, start=1):
            lbl = args.label if len(captured) == 1 else f"{args.label}_{idx}"
            frames_with_labels.append((frame, lbl))

    if not frames_with_labels:
        parser.print_help()
        return 0

    if not args.id_dosen.strip() and not args.name.strip():
        print("[ERROR] Wajib mengisi minimal --name atau --id-dosen.")
        return 1

    resolved_name = args.name.strip() or args.id_dosen.strip()
    resolved_id = args.id_dosen.strip() or (
        resolved_name.lower().replace(" ", "_").replace(".", "")[:24]
    )

    embedder.ensure_models_ready()
    saved_count = 0
    for frame, lbl in frames_with_labels:
        try:
            detected = embedder.extract_single_face(frame, strict_single=False)
            record = repo.register_face(
                id_dosen=resolved_id,
                nama_dosen=resolved_name,
                embedding=detected.embedding,
                label=lbl,
                room_id=args.room_id or cfg.room_id,
                lecture_id=args.lecture_id or cfg.default_lecture_id,
                sync_supabase=not args.local_only,
            )
            saved_count += 1
            print(
                f"[OK] Terdaftar: {record.display_name} (id_dosen={record.id_dosen}, "
                f"label={record.label}, dim=128, source={record.source}, "
                f"confidence={detected.confidence:.2f})"
            )
        except Exception as exc:
            print(f"[GAGAL] Sampel '{lbl}' tidak dapat diproses: {exc}")

    return 0 if saved_count > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
