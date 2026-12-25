"""
Dual-Backend 128-dim Face Embedder untuk Box Archive (SFace + YuNet).

Menghasilkan vektor embedding `float32` sepanjang 128 dimensi (L2-normalized)
yang 100% kompatibel dengan tabel Supabase `public.face_embeddings (VECTOR(128))`
dan pencocokan Cosine Similarity / Cosine Distance (`vector_cosine_ops`).

Arsitektur Dual-Backend (`ENGINE=auto`):
1. `deepface` (Primary bila paket `deepface` terpasang):
   Memakai `DeepFace.represent(model_name="SFace", detector_backend="yunet")`
   dengan `enforce_detection=True` + filter skor kepercayaan wajah.
2. `opencv_sface` (Fallback otomatis & super cepat di CPU tanpa TensorFlow):
   Memakai `cv2.FaceDetectorYN` (YuNet) + `cv2.FaceRecognizerSF` (SFace) bawaan OpenCV
   dengan bobot ONNX resmi OpenCV Zoo (~38 MB, identik dengan yang dipakai DeepFace).
"""

from __future__ import annotations

import importlib.util
import logging
import threading
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import cv2
import numpy as np

LOGGER = logging.getLogger(__name__)

EMBEDDING_DIM = 128

YUNET_FILENAME = "face_detection_yunet_2023mar.onnx"
SFACE_FILENAME = "face_recognition_sface_2021dec.onnx"

YUNET_MODEL_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_detection_yunet/face_detection_yunet_2023mar.onnx"
)
SFACE_MODEL_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_recognition_sface/face_recognition_sface_2021dec.onnx"
)


@dataclass(frozen=True)
class DetectedFace:
    """Hasil deteksi & ekstraksi embedding satu wajah pada frame BGR."""

    x: int
    y: int
    w: int
    h: int
    confidence: float
    embedding: np.ndarray  # shape (128,), dtype float32, L2-normalized

    @property
    def area(self) -> int:
        return max(0, self.w) * max(0, self.h)


def normalize_embedding(vector: np.ndarray | list[float]) -> np.ndarray:
    """Validasi panjang 128 dimensi dan lakukan normalisasi L2."""
    arr = np.asarray(vector, dtype=np.float32).reshape(-1)
    if arr.shape != (EMBEDDING_DIM,):
        raise ValueError(
            f"Dimensi face embedding harus {EMBEDDING_DIM}, diterima {arr.shape}."
        )
    norm = float(np.linalg.norm(arr))
    if norm == 0.0 or not np.isfinite(norm):
        raise ValueError("Face embedding tidak valid (norm nol atau NaN).")
    return (arr / norm).astype(np.float32)


def cosine_similarity(a: np.ndarray | list[float], b: np.ndarray | list[float]) -> float:
    """Hitung Cosine Similarity dalam rentang [-1.0, 1.0] (semakin tinggi = semakin mirip)."""
    va = np.asarray(a, dtype=np.float32).reshape(-1)
    vb = np.asarray(b, dtype=np.float32).reshape(-1)
    if va.shape != vb.shape or va.size == 0:
        return 0.0
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom == 0.0:
        return 0.0
    return float(np.clip(np.dot(va, vb) / denom, -1.0, 1.0))


def cosine_distance(a: np.ndarray | list[float], b: np.ndarray | list[float]) -> float:
    """Hitung Cosine Distance (1 - similarity), identik dengan operator `<=>` pgvector."""
    return float(1.0 - cosine_similarity(a, b))


def _download_file_atomic(url: str, destination: Path, timeout: int = 60) -> Path:
    """Unduh file bobot ONNX secara atomik agar tidak korup bila koneksi terputus."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file() and destination.stat().st_size > 10_000:
        return destination

    tmp_path = destination.with_suffix(destination.suffix + ".tmp")
    LOGGER.info("Mengunduh model %s ke %s ...", destination.name, destination)
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "BoxArchive-FaceRecognition/1.0"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            with tmp_path.open("wb") as out_file:
                while True:
                    chunk = resp.read(1024 * 128)
                    if not chunk:
                        break
                    out_file.write(chunk)
        if not tmp_path.is_file() or tmp_path.stat().st_size < 10_000:
            raise RuntimeError(f"Ukuran file model tidak valid: {destination.name}")
        tmp_path.replace(destination)
        LOGGER.info("Berhasil mengunduh model %s.", destination.name)
        return destination
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def is_deepface_available() -> bool:
    """Periksa apakah library `deepface` terpasang di environment Python saat ini."""
    return importlib.util.find_spec("deepface") is not None


class SFaceEmbedder:
    """
    Mesin ekstraksi embedding wajah SFace (128 dimensi) + detektor wajah YuNet.
    Thread-safe untuk dipakai bersamaan oleh loop kamera dan web dashboard.
    """

    def __init__(
        self,
        *,
        engine: Literal["auto", "deepface", "opencv_sface"] = "auto",
        models_dir: Path | str | None = None,
        min_face_confidence: float = 0.70,
        min_face_size_px: int = 40,
        model_name: str = "SFace",
        detector_backend: str = "yunet",
    ) -> None:
        self.requested_engine = engine
        self.models_dir = Path(
            models_dir or (Path(__file__).resolve().parent / "models")
        ).resolve()
        self.min_face_confidence = float(min_face_confidence)
        self.min_face_size_px = int(min_face_size_px)
        self.model_name = model_name
        self.detector_backend = detector_backend

        self.active_engine: Literal["deepface", "opencv_sface"] = self._resolve_engine()
        self._lock = threading.Lock()
        self._yunet: Any = None
        self._sface: Any = None

    def _resolve_engine(self) -> Literal["deepface", "opencv_sface"]:
        if self.requested_engine == "deepface":
            if not is_deepface_available():
                raise RuntimeError(
                    "FACE_ENGINE=deepface dipilih, namun paket `deepface` belum terpasang. "
                    "Pasang dengan `pip install deepface` atau gunakan FACE_ENGINE=auto."
                )
            return "deepface"
        if self.requested_engine == "opencv_sface":
            return "opencv_sface"
        # Mode auto: pakai DeepFace bila tersedia, selain itu native OpenCV YuNet+SFace
        if is_deepface_available():
            return "deepface"
        return "opencv_sface"

    def ensure_models_ready(self) -> dict[str, str]:
        """
        Pastikan bobot model siap secara lokal sebelum demo pameran kampus (100% offline).
        """
        if self.active_engine == "deepface":
            return {
                "engine": "deepface",
                "model_name": self.model_name,
                "detector_backend": self.detector_backend,
            }

        yunet_path = _download_file_atomic(
            YUNET_MODEL_URL, self.models_dir / YUNET_FILENAME
        )
        sface_path = _download_file_atomic(
            SFACE_MODEL_URL, self.models_dir / SFACE_FILENAME
        )
        self._init_opencv_models(yunet_path, sface_path)
        return {
            "engine": "opencv_sface",
            "yunet_path": str(yunet_path),
            "sface_path": str(sface_path),
        }

    def _init_opencv_models(self, yunet_path: Path, sface_path: Path) -> None:
        if self._yunet is None:
            self._yunet = cv2.FaceDetectorYN.create(
                str(yunet_path),
                "",
                (320, 320),
                score_threshold=self.min_face_confidence,
                nms_threshold=0.3,
                top_k=5000,
            )
        if self._sface is None:
            self._sface = cv2.FaceRecognizerSF.create(str(sface_path), "")

    def _ensure_opencv_loaded(self) -> None:
        if self._yunet is not None and self._sface is not None:
            return
        yunet_path = _download_file_atomic(
            YUNET_MODEL_URL, self.models_dir / YUNET_FILENAME
        )
        sface_path = _download_file_atomic(
            SFACE_MODEL_URL, self.models_dir / SFACE_FILENAME
        )
        self._init_opencv_models(yunet_path, sface_path)

    def detect_and_embed(self, frame_bgr: np.ndarray) -> list[DetectedFace]:
        """
        Deteksi seluruh wajah valid pada frame BGR dan ekstrak embedding 128-dim SFace.
        Mengembalikan list kosong `[]` apabila tidak ada wajah valid (tidak halusinasi box).
        """
        if frame_bgr is None or frame_bgr.size == 0 or frame_bgr.ndim != 3:
            return []

        with self._lock:
            if self.active_engine == "deepface":
                return self._detect_deepface(frame_bgr)
            return self._detect_opencv_sface(frame_bgr)

    def _detect_deepface(self, frame_bgr: np.ndarray) -> list[DetectedFace]:
        from deepface import DeepFace  # type: ignore[import-not-found]

        try:
            results = DeepFace.represent(
                img_path=frame_bgr,
                model_name=self.model_name,
                detector_backend=self.detector_backend,
                enforce_detection=True,
                align=True,
            )
        except ValueError:
            # Tidak ada wajah yang terdeteksi pada frame ini (normal)
            return []

        faces: list[DetectedFace] = []
        img_h, img_w = frame_bgr.shape[:2]
        for item in results:
            conf = float(item.get("face_confidence", 1.0))
            if conf < self.min_face_confidence:
                continue

            area = item.get("facial_area") or {}
            x = max(0, int(area.get("x", 0)))
            y = max(0, int(area.get("y", 0)))
            w = max(0, min(int(area.get("w", 0)), img_w - x))
            h = max(0, min(int(area.get("h", 0)), img_h - y))
            if w < self.min_face_size_px or h < self.min_face_size_px:
                continue

            embedding = normalize_embedding(item["embedding"])
            faces.append(
                DetectedFace(x=x, y=y, w=w, h=h, confidence=conf, embedding=embedding)
            )

        faces.sort(key=lambda f: f.area, reverse=True)
        return faces

    def _detect_opencv_sface(self, frame_bgr: np.ndarray) -> list[DetectedFace]:
        self._ensure_opencv_loaded()
        img_h, img_w = frame_bgr.shape[:2]
        self._yunet.setInputSize((img_w, img_h))

        _ret, raw_faces = self._yunet.detect(frame_bgr)
        if raw_faces is None or len(raw_faces) == 0:
            return []

        faces: list[DetectedFace] = []
        for row in raw_faces:
            conf = float(row[-1])
            if conf < self.min_face_confidence:
                continue

            x = max(0, int(round(float(row[0]))))
            y = max(0, int(round(float(row[1]))))
            w = max(0, min(int(round(float(row[2]))), img_w - x))
            h = max(0, min(int(round(float(row[3]))), img_h - y))
            if w < self.min_face_size_px or h < self.min_face_size_px:
                continue

            aligned = self._sface.alignCrop(frame_bgr, row)
            feat = self._sface.feature(aligned)
            embedding = normalize_embedding(feat)
            faces.append(
                DetectedFace(x=x, y=y, w=w, h=h, confidence=conf, embedding=embedding)
            )

        faces.sort(key=lambda f: f.area, reverse=True)
        return faces

    def extract_single_face(
        self,
        frame_bgr: np.ndarray,
        *,
        strict_single: bool = False,
    ) -> DetectedFace:
        """
        Ekstrak satu wajah utama dari foto selfie / capture webcam untuk registrasi dosen.
        """
        faces = self.detect_and_embed(frame_bgr)
        if not faces:
            raise ValueError(
                "Tidak ada wajah yang terdeteksi jelas pada foto. "
                "Pastikan pencahayaan cukup terang dan wajah menghadap kamera."
            )
        if strict_single and len(faces) > 1:
            raise ValueError(
                f"Terdeteksi {len(faces)} wajah pada foto registrasi. "
                "Gunakan foto dengan hanya 1 wajah dosen agar embedding akurat."
            )
        return faces[0]


def load_image_bgr(image_path: Path | str) -> np.ndarray:
    """Baca file foto (.jpg/.png/.webp) dengan aman termasuk path karakter non-ASCII Windows."""
    path = Path(image_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"File foto tidak ditemukan: {path}")
    raw_bytes = np.fromfile(str(path), dtype=np.uint8)
    frame = cv2.imdecode(raw_bytes, cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError(f"File bukan gambar yang valid atau rusak: {path}")
    return frame


def decode_image_bytes_bgr(data: bytes) -> np.ndarray:
    """Decode byte gambar upload (multipart/base64) menjadi array BGR OpenCV."""
    if not data:
        raise ValueError("Data gambar kosong.")
    arr = np.frombuffer(data, dtype=np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("Format gambar tidak dikenali. Gunakan JPG atau PNG.")
    return frame
