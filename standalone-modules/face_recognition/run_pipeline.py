"""
Entrypoint Utama Real-Time Face Recognition Pipeline Box Archive (FR-01 – FR-03).

Fitur:
- Deteksi & verifikasi wajah dosen real-time memakai SFace (128-dim) + YuNet (`DeepFace` / native `OpenCV`).
- Membaca embedding aktif dari Supabase (`public.face_embeddings`) dan/atau lokal JSON (`storage/local_embeddings.json`).
- Debouncing (`CONFIRM_FRAMES`) + Grace Period (`GRACE_PERIOD_SECONDS`) + validasi jadwal opsional.
- Mengirim sinyal otomatis ke Backend FastAPI `POST /api/v1/iot/room-status` (dengan fallback simulasi offline).
- 4 Mode Pengoperasian:
  1. `--web` (Default)  : Live Web Dashboard di `http://127.0.0.1:8090` (kompatibel headless OpenCV, cocok untuk demo pameran!)
  2. `--window`         : Jendela OpenCV desktop (`cv2.imshow`, bila `opencv-python` GUI terpasang)
  3. `--headless`       : Mode daemon/terminal tanpa UI
  4. `--image foto.jpg` : Uji pengenalan wajah pada 1 foto statis tanpa webcam
"""

from __future__ import annotations

import argparse
import logging
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

MODULE_DIR = Path(__file__).resolve().parent
if str(MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(MODULE_DIR))

from backend_trigger import BackendIoTTrigger
from config import FaceRecognitionConfig, load_config
from embedder import DetectedFace, SFaceEmbedder, decode_image_bytes_bgr, load_image_bgr
from repository import HybridFaceRepository, RegisteredFace, find_best_match
from state_tracker import ClassroomPresenceTracker
from web_dashboard import create_web_server

LOGGER = logging.getLogger(__name__)


@dataclass
class RenderedDetection:
    face: DetectedFace
    label: str
    similarity: float
    is_match: bool
    id_dosen: str = ""


def _has_opencv_gui() -> bool:
    try:
        info = cv2.getBuildInformation()
        for line in info.splitlines():
            if "GUI:" in line:
                return "NONE" not in line.upper()
    except Exception:
        pass
    return False


def _open_video_capture(source: int | str) -> cv2.VideoCapture:
    """Buka kamera dengan DirectShow di Windows (lebih cepat & menghindari warning FFMPEG)."""
    if isinstance(source, int) and sys.platform.startswith("win"):
        cap = cv2.VideoCapture(source, cv2.CAP_DSHOW)
        if cap.isOpened():
            return cap
        cap.release()
    return cv2.VideoCapture(source)


def _list_available_cameras(max_indices: int = 4) -> list[int]:
    """Deteksi daftar index kamera yang dapat dibuka."""
    found: list[int] = []
    for idx in range(max_indices):
        cap = _open_video_capture(idx)
        if cap.isOpened():
            found.append(idx)
        cap.release()
    return found


def _make_placeholder_frame(message: str) -> np.ndarray:
    frame = np.full((420, 680, 3), (24, 30, 46), dtype=np.uint8)
    cv2.putText(
        frame,
        "Box Archive - Face Recognition",
        (36, 175),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.95,
        (56, 189, 248),
        2,
    )
    cv2.putText(
        frame,
        message[:62],
        (36, 225),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (226, 232, 240),
        1,
    )
    cv2.putText(
        frame,
        "Gunakan form Upload Foto Selfie di sebelah kanan atau cek webcam.",
        (36, 260),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (148, 163, 184),
        1,
    )
    return frame


class FaceRecognitionRuntime:
    """Orkestrator runtime kamera real-time, deteksi SFace, tracker, dan trigger IoT."""

    def __init__(self, cfg: FaceRecognitionConfig) -> None:
        self.cfg = cfg
        self.embedder = SFaceEmbedder(
            engine=cfg.engine,
            models_dir=cfg.models_dir,
            min_face_confidence=cfg.min_face_confidence,
            min_face_size_px=cfg.min_face_size_px,
            model_name=cfg.model_name,
            detector_backend=cfg.detector_backend,
        )
        self.repo = HybridFaceRepository(
            storage_mode=cfg.storage_mode,
            storage_dir=cfg.storage_dir,
            supabase_url=cfg.supabase_url,
            supabase_key=cfg.supabase_key,
            model_name=cfg.model_name,
        )
        self.tracker = ClassroomPresenceTracker(
            room_id=cfg.room_id,
            default_lecture_id=cfg.default_lecture_id,
            confirm_frames=cfg.confirm_frames,
            grace_period_seconds=cfg.grace_period_seconds,
            validate_schedule=cfg.validate_schedule,
        )
        self.trigger = BackendIoTTrigger(
            backend_api_url=cfg.backend_api_url,
            timeout_seconds=cfg.backend_timeout_seconds,
            dry_run=cfg.backend_dry_run,
        )

        self._lock = threading.Lock()
        self.known_faces: list[RegisteredFace] = []
        self._latest_raw_frame: np.ndarray | None = None
        self._latest_jpeg: bytes | None = None
        self._detections: list[RenderedDetection] = []
        self._fps: float = 0.0
        self._last_schedule_check: float = 0.0
        self._cached_schedule: Any = None
        self.is_running: bool = False
        self._camera_thread: threading.Thread | None = None
        self._camera_switch_requested: bool = False
        self._current_camera_source: int | str = cfg.resolved_camera_source()

    def initialize(self) -> None:
        """Muat model SFace + YuNet dan seluruh embedding dosen aktif."""
        self.embedder.ensure_models_ready()
        count = self.reload_faces()
        LOGGER.info(
            "Pipeline siap! Engine=%s | Storage=%s | Jumlah sampel dosen aktif=%d",
            self.embedder.active_engine,
            self.repo.last_load_source,
            count,
        )

    def reload_faces(self) -> int:
        faces = self.repo.load_active_faces()
        with self._lock:
            self.known_faces = faces
        return len(faces)

    def _get_schedule_cached(self) -> Any:
        if not self.cfg.validate_schedule:
            return None
        now = time.monotonic()
        if now - self._last_schedule_check >= 30.0:
            self._cached_schedule = self.repo.get_active_schedule_for_room(
                self.cfg.room_id
            )
            self._last_schedule_check = now
        return self._cached_schedule

    def process_frame(self, frame_bgr: np.ndarray) -> tuple[list[RenderedDetection], Any]:
        """Jalankan 1 siklus deteksi + pencocokan + update state tracker."""
        detected_faces = self.embedder.detect_and_embed(frame_bgr)
        with self._lock:
            known_snapshot = list(self.known_faces)

        rendered: list[RenderedDetection] = []
        best_authorized_face: RegisteredFace | None = None
        best_authorized_sim: float = -1.0

        for face in detected_faces:
            match = find_best_match(
                face.embedding,
                known_snapshot,
                match_threshold=self.cfg.match_threshold,
            )
            if match.is_match and match.matched_face is not None:
                rendered.append(
                    RenderedDetection(
                        face=face,
                        label=match.matched_face.display_name,
                        similarity=match.similarity,
                        is_match=True,
                        id_dosen=match.matched_face.id_dosen,
                    )
                )
                if match.similarity > best_authorized_sim:
                    best_authorized_sim = match.similarity
                    best_authorized_face = match.matched_face
            else:
                rendered.append(
                    RenderedDetection(
                        face=face,
                        label="UNKNOWN",
                        similarity=match.similarity,
                        is_match=False,
                    )
                )

        schedule = self._get_schedule_cached()
        with self._lock:
            event = self.tracker.observe(
                best_authorized_face,
                similarity=max(0.0, best_authorized_sim),
                active_schedule=schedule,
            )
            self._detections = rendered

        if event is not None:
            threading.Thread(
                target=self.trigger.send_event,
                args=(event,),
                daemon=True,
            ).start()

        return rendered, event

    def draw_overlay(self, frame_bgr: np.ndarray) -> np.ndarray:
        """Gambar bounding box wajah dan banner status kelas pada salinan frame."""
        canvas = frame_bgr.copy()
        with self._lock:
            detections = list(self._detections)
            snap = self.tracker.snapshot()
            fps = self._fps

        for det in detections:
            x, y, w, h = det.face.x, det.face.y, det.face.w, det.face.h
            color = (34, 197, 94) if det.is_match else (68, 68, 239)  # BGR hijau / merah
            cv2.rectangle(canvas, (x, y), (x + w, y + h), color, 2)
            caption = f"{det.label} ({det.similarity:.2f})"
            text_y = max(y - 10, 26)
            (tw, th), _ = cv2.getTextSize(caption, cv2.FONT_HERSHEY_SIMPLEX, 0.58, 2)
            cv2.rectangle(
                canvas,
                (x, max(0, text_y - th - 8)),
                (x + tw + 10, text_y + 4),
                color,
                -1,
            )
            cv2.putText(
                canvas,
                caption,
                (x + 5, text_y - 2),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.58,
                (255, 255, 255),
                2,
            )

        # Banner status bagian atas
        banner_color = (22, 101, 52) if snap.is_class_active else (30, 41, 59)
        cv2.rectangle(canvas, (0, 0), (canvas.shape[1], 40), banner_color, -1)
        header = (
            f"{'AKTIF' if snap.is_class_active else 'STANDBY'} | "
            f"{snap.room_id} ({snap.lecture_id}) | "
            f"Dosen: {snap.active_lecturer_name or '-'} | FPS: {fps:.1f}"
        )
        cv2.putText(
            canvas,
            header[:85],
            (12, 26),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (255, 255, 255),
            2,
        )
        return canvas

    def _encode_jpeg(self, frame_bgr: np.ndarray) -> bytes | None:
        ok, buf = cv2.imencode(".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
        return buf.tobytes() if ok else None

    def _camera_loop(self) -> None:
        while self.is_running:
            with self._lock:
                source = self._current_camera_source
                self._camera_switch_requested = False

            cap = _open_video_capture(source)
            if not cap.isOpened():
                LOGGER.warning(
                    "Kamera (%s) belum dapat dibuka. Dashboard tetap aktif untuk mode upload foto.",
                    source,
                )
                placeholder = _make_placeholder_frame(f"Kamera ({source}) tidak terdeteksi.")
                with self._lock:
                    self._latest_jpeg = self._encode_jpeg(placeholder)
                for _ in range(20):
                    if not self.is_running or self._camera_switch_requested:
                        break
                    time.sleep(0.1)
                continue

            LOGGER.info("Kamera (%s) aktif.", source)
            frame_idx = 0
            fps_t0 = time.monotonic()
            fps_counter = 0

            try:
                while self.is_running and not self._camera_switch_requested:
                    ok, frame = cap.read()
                    if not ok or frame is None:
                        time.sleep(0.1)
                        continue

                    frame_idx += 1
                    fps_counter += 1
                    now = time.monotonic()
                    if now - fps_t0 >= 1.0:
                        with self._lock:
                            self._fps = round(fps_counter / (now - fps_t0), 1)
                        fps_t0 = now
                        fps_counter = 0

                    with self._lock:
                        self._latest_raw_frame = frame.copy()

                    if frame_idx % self.cfg.process_every_n_frames == 0:
                        try:
                            self.process_frame(frame)
                        except Exception as exc:
                            LOGGER.warning("Kesalahan deteksi frame: %s", exc)

                    annotated = self.draw_overlay(frame)
                    jpg = self._encode_jpeg(annotated)
                    if jpg:
                        with self._lock:
                            self._latest_jpeg = jpg
            finally:
                cap.release()

    def switch_camera(self, camera_source: str) -> int | str:
        """Ganti index/URL kamera secara live tanpa restart dashboard."""
        raw = str(camera_source).strip()
        if not raw:
            raise ValueError("Index atau sumber kamera tidak boleh kosong.")
        parsed: int | str = int(raw) if raw.isdigit() else raw
        with self._lock:
            self._current_camera_source = parsed
            self._camera_switch_requested = True
            self._latest_raw_frame = None
        return parsed

    def start_background_camera(self) -> None:
        if self.is_running:
            return
        self.is_running = True
        self._camera_thread = threading.Thread(
            target=self._camera_loop, name="camera-loop", daemon=True
        )
        self._camera_thread.start()

    def stop(self) -> None:
        self.is_running = False
        with self._lock:
            end_event = self.tracker.force_end("Pipeline Face Recognition dihentikan.")
        if end_event is not None:
            self.trigger.send_event(end_event)
        if self._camera_thread is not None:
            self._camera_thread.join(timeout=2.0)

    def get_latest_jpeg(self) -> bytes | None:
        with self._lock:
            return self._latest_jpeg

    def get_status_payload(self) -> dict[str, Any]:
        with self._lock:
            snap = self.tracker.snapshot().model_dump(mode="json")
            faces_view = [
                {
                    "id_face": f.id_face,
                    "id_dosen": f.id_dosen,
                    "nama_dosen": f.display_name,
                    "label": f.label,
                    "lecture_id": f.lecture_id,
                    "source": f.source,
                }
                for f in self.known_faces
            ]
            fps = self._fps

        return {
            "engine": self.embedder.active_engine,
            "model_name": self.cfg.model_name,
            "storage_source": self.repo.last_load_source,
            "camera_source": str(self._current_camera_source),
            "match_threshold": self.cfg.match_threshold,
            "fps": fps,
            "tracker": snap,
            "registered_faces": faces_view,
            "trigger_logs": self.trigger.get_recent_logs(15),
        }

    def _resolve_registration_ids(self, id_dosen: str, nama_dosen: str) -> tuple[str, str]:
        clean_name = nama_dosen.strip() or id_dosen.strip()
        if not clean_name:
            raise ValueError("Nama dosen atau ID dosen wajib diisi.")
        clean_id = id_dosen.strip() or (
            clean_name.lower().replace(" ", "_").replace(".", "")[:24]
        )
        return clean_id, clean_name

    def register_from_webcam(
        self,
        *,
        id_dosen: str,
        nama_dosen: str,
        label: str = "depan",
        lecture_id: str = "",
    ) -> RegisteredFace:
        with self._lock:
            frame = None if self._latest_raw_frame is None else self._latest_raw_frame.copy()
        if frame is None:
            raise ValueError(
                "Frame webcam belum tersedia. Pastikan kamera aktif atau gunakan Upload Foto Selfie."
            )
        clean_id, clean_name = self._resolve_registration_ids(id_dosen, nama_dosen)
        detected = self.embedder.extract_single_face(frame, strict_single=False)
        rec = self.repo.register_face(
            id_dosen=clean_id,
            nama_dosen=clean_name,
            embedding=detected.embedding,
            label=label or "depan",
            room_id=self.cfg.room_id,
            lecture_id=lecture_id or self.cfg.default_lecture_id,
        )
        self.reload_faces()
        return rec

    def register_from_image_bytes(
        self,
        *,
        image_bytes: bytes,
        id_dosen: str,
        nama_dosen: str,
        label: str = "depan",
        lecture_id: str = "",
    ) -> RegisteredFace:
        frame = decode_image_bytes_bgr(image_bytes)
        clean_id, clean_name = self._resolve_registration_ids(id_dosen, nama_dosen)
        detected = self.embedder.extract_single_face(frame, strict_single=False)
        rec = self.repo.register_face(
            id_dosen=clean_id,
            nama_dosen=clean_name,
            embedding=detected.embedding,
            label=label or "depan",
            room_id=self.cfg.room_id,
            lecture_id=lecture_id or self.cfg.default_lecture_id,
        )
        self.reload_faces()
        return rec

    def delete_registered_face(self, id_face: str) -> bool:
        ok = self.repo.delete_face(id_face)
        self.reload_faces()
        return ok

    def force_end_session(self) -> None:
        with self._lock:
            event = self.tracker.force_end("Sesi diakhiri manual melalui Dashboard.")
        if event is not None:
            self.trigger.send_event(event)


def _run_static_image_test(runtime: FaceRecognitionRuntime, image_path: Path) -> int:
    frame = load_image_bgr(image_path)
    detections, _event = runtime.process_frame(frame)
    print(f"File uji: {image_path} | Jumlah wajah terdeteksi: {len(detections)}")
    for idx, det in enumerate(detections, start=1):
        status = "MATCH (DOSEN TERDAFTAR)" if det.is_match else "UNKNOWN (BUKAN DOSEN)"
        print(
            f"  #{idx} {status} -> {det.label} | Cosine Similarity={det.similarity:.4f} "
            f"(threshold={runtime.cfg.match_threshold}) | Box=({det.face.x},{det.face.y},{det.face.w},{det.face.h})"
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Box Archive — Real-Time Face Recognition Pipeline (SFace + YuNet)"
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help="Jalankan Live Web Dashboard di browser (default).",
    )
    parser.add_argument(
        "--window",
        action="store_true",
        help="Tampilkan jendela OpenCV desktop (`cv2.imshow`), butuh `opencv-python` GUI.",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Jalankan mode background terminal tanpa tampilan GUI/Web.",
    )
    parser.add_argument(
        "--image",
        type=Path,
        default=None,
        help="Uji pengenalan wajah pada 1 file gambar statis tanpa webcam.",
    )
    parser.add_argument(
        "--camera",
        type=str,
        default=None,
        help="Index kamera (0, 1, 2, ...) atau URL RTSP (default: 0 = webcam bawaan).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port Web Dashboard (default: 8090).",
    )
    parser.add_argument(
        "--local-only",
        action="store_true",
        help="Paksa mode penyimpanan lokal offline tanpa menghubungi Supabase.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulasikan trigger IoT lokal tanpa mengirim HTTP POST ke FastAPI backend.",
    )
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    cfg = load_config()
    if args.camera is not None:
        cfg = cfg.model_copy(update={"camera_source": args.camera})
    if args.port:
        cfg = cfg.model_copy(update={"web_port": args.port})
    if args.local_only:
        cfg = cfg.model_copy(update={"storage_mode": "local"})
    if args.dry_run:
        cfg = cfg.model_copy(update={"backend_dry_run": True})

    runtime = FaceRecognitionRuntime(cfg)
    runtime.initialize()

    if args.image is not None:
        return _run_static_image_test(runtime, args.image)

    if args.window:
        if not _has_opencv_gui():
            LOGGER.warning(
                "OpenCV yang terpasang bersifat headless (`opencv-python-headless`) sehingga `cv2.imshow` "
                "tidak tersedia. Otomatis beralih ke Live Web Dashboard!"
            )
            args.web = True
        else:
            cap = _open_video_capture(cfg.resolved_camera_source())
            if not cap.isOpened():
                raise RuntimeError("Kamera tidak dapat dibuka.")
            print("Kamera aktif (Desktop Mode). Tekan Q untuk keluar.")
            frame_idx = 0
            try:
                while True:
                    ok, frame = cap.read()
                    if not ok:
                        break
                    frame_idx += 1
                    if frame_idx % cfg.process_every_n_frames == 0:
                        runtime.process_frame(frame)
                    cv2.imshow("Box Archive - Face Recognition", runtime.draw_overlay(frame))
                    if cv2.waitKey(1) & 0xFF == ord("q"):
                        break
            finally:
                cap.release()
                cv2.destroyAllWindows()
                runtime.stop()
            return 0

    if args.headless:
        runtime.start_background_camera()
        print("Face Recognition berjalan dalam mode headless. Tekan Ctrl+C untuk berhenti.")
        try:
            while True:
                time.sleep(1.0)
        except KeyboardInterrupt:
            pass
        finally:
            runtime.stop()
        return 0

    # Default: Live Web Dashboard (paling stabil & siap pameran!)
    runtime.start_background_camera()
    server = create_web_server(runtime, host=cfg.web_host, port=cfg.web_port)
    url = f"http://{cfg.web_host}:{cfg.web_port}"
    print("=" * 68)
    print(f"  Box Archive Face Recognition Dashboard aktif di: {url}")
    print(f"  Engine: {runtime.embedder.active_engine} (SFace 128-dim + YuNet)")
    print(f"  Storage: {runtime.repo.last_load_source} | Dosen aktif: {len(runtime.known_faces)}")
    print("  Buka URL di atas pada Chrome/Edge. Tekan Ctrl+C untuk berhenti.")
    print("=" * 68)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nMenghentikan Face Recognition Dashboard...")
    finally:
        server.shutdown()
        server.server_close()
        runtime.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
