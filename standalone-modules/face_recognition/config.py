"""
Konfigurasi modul Face Recognition Pipeline Box Archive.
Membaca environment dari `face_recognition/.env`, fallback ke root `.env`,
dan `apps/backend/.env` secara aman tanpa menimpa variabel OS yang sudah diset.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field

MODULE_ROOT = Path(__file__).resolve().parent
REPO_ROOT = MODULE_ROOT.parent


def load_face_env() -> None:
    """Muat file `.env` berurutan dari folder face_recognition, repo root, lalu backend."""
    for env_path in (
        MODULE_ROOT / ".env",
        REPO_ROOT / ".env",
        REPO_ROOT / "apps" / "backend" / ".env",
    ):
        if env_path.is_file():
            load_dotenv(env_path, override=False)


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError:
        return default


class FaceRecognitionConfig(BaseModel):
    """Pengaturan utama pipeline Face Recognition (SFace 128-dim + YuNet)."""

    # Engine & Model
    engine: Literal["auto", "deepface", "opencv_sface"] = "auto"
    model_name: str = "SFace"
    detector_backend: str = "yunet"
    embedding_dim: int = 128
    match_threshold: float = Field(default=0.42, ge=0.0, le=1.0)
    min_face_confidence: float = Field(default=0.70, ge=0.1, le=1.0)
    min_face_size_px: int = Field(default=40, ge=16)

    # Kamera & Pemrosesan Real-Time
    camera_source: str = "0"
    process_every_n_frames: int = Field(default=5, ge=1)
    confirm_frames: int = Field(default=3, ge=1)
    grace_period_seconds: float = Field(default=15.0, ge=1.0)

    # Identitas Ruangan & Validasi Jadwal
    room_id: str = "R-301"
    default_lecture_id: str = "L-101"
    validate_schedule: bool = False

    # Penyimpanan Hybrid (Supabase public.face_embeddings <-> Lokal JSON)
    storage_mode: Literal["auto", "supabase", "local"] = "auto"
    supabase_url: str = ""
    supabase_key: str = ""
    models_dir: Path = MODULE_ROOT / "models"
    storage_dir: Path = MODULE_ROOT / "storage"

    # Trigger Backend FastAPI (POST /api/v1/iot/room-status)
    backend_api_url: str = "http://localhost:8000"
    backend_timeout_seconds: float = Field(default=4.0, ge=0.5)
    backend_dry_run: bool = False

    # Web Dashboard Preview (solusi ramah demo & kompatibel opencv-python-headless)
    web_host: str = "127.0.0.1"
    web_port: int = Field(default=8090, ge=1024, le=65535)

    def resolved_camera_source(self) -> int | str:
        raw = self.camera_source.strip()
        if raw.isdigit():
            return int(raw)
        return raw


def load_config() -> FaceRecognitionConfig:
    """Bangun konfigurasi dari variabel environment saat ini."""
    load_face_env()

    engine_raw = os.getenv("FACE_ENGINE", "auto").strip().lower()
    engine: Literal["auto", "deepface", "opencv_sface"] = (
        engine_raw if engine_raw in ("auto", "deepface", "opencv_sface") else "auto"
    )

    storage_raw = os.getenv("FACE_STORAGE_MODE", "auto").strip().lower()
    storage_mode: Literal["auto", "supabase", "local"] = (
        storage_raw if storage_raw in ("auto", "supabase", "local") else "auto"
    )

    supabase_key = (
        os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        or os.getenv("SUPABASE_KEY", "").strip()
    )

    models_dir_raw = os.getenv("FACE_MODELS_DIR", "").strip()
    storage_dir_raw = os.getenv("FACE_STORAGE_DIR", "").strip()

    return FaceRecognitionConfig(
        engine=engine,
        model_name=os.getenv("FACE_MODEL_NAME", "SFace").strip() or "SFace",
        detector_backend=os.getenv("FACE_DETECTOR_BACKEND", "yunet").strip() or "yunet",
        match_threshold=_env_float("MATCH_THRESHOLD", 0.42),
        min_face_confidence=_env_float("MIN_FACE_CONFIDENCE", 0.70),
        min_face_size_px=_env_int("MIN_FACE_SIZE_PX", 40),
        camera_source=os.getenv("CAMERA_SOURCE", "0").strip() or "0",
        process_every_n_frames=_env_int("PROCESS_EVERY_N_FRAMES", 5),
        confirm_frames=_env_int("CONFIRM_FRAMES", 3),
        grace_period_seconds=_env_float("GRACE_PERIOD_SECONDS", 15.0),
        room_id=os.getenv("ROOM_ID", "R-301").strip() or "R-301",
        default_lecture_id=os.getenv("LECTURE_ID", "L-101").strip() or "L-101",
        validate_schedule=_env_bool("VALIDATE_SCHEDULE", False),
        storage_mode=storage_mode,
        supabase_url=os.getenv("SUPABASE_URL", "").strip(),
        supabase_key=supabase_key,
        models_dir=Path(models_dir_raw).resolve()
        if models_dir_raw
        else (MODULE_ROOT / "models"),
        storage_dir=Path(storage_dir_raw).resolve()
        if storage_dir_raw
        else (MODULE_ROOT / "storage"),
        backend_api_url=os.getenv("BACKEND_API_URL", "http://localhost:8000")
        .strip()
        .rstrip("/"),
        backend_timeout_seconds=_env_float("BACKEND_TIMEOUT_SECONDS", 4.0),
        backend_dry_run=_env_bool("BACKEND_DRY_RUN", False),
        web_host=os.getenv("FACE_WEB_HOST", "127.0.0.1").strip() or "127.0.0.1",
        web_port=_env_int("FACE_WEB_PORT", 8090),
    )
