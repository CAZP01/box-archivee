"""
Unit & Integration Tests untuk Face Recognition Pipeline Box Archive (SFace 128-dim):
- Validasi dimensi 128-dim, normalisasi L2, Cosine Similarity & Cosine Distance
- Parsing format `VECTOR(128)` Supabase (`pgvector`)
- Hybrid Repository (simpan, muat, hapus lokal & multi-dosen + penolakan Unknown)
- State Machine Debouncing (`confirm_frames`), Grace Period (`grace_period_seconds`), & validasi jadwal
- FastAPI Backend IoT Trigger (`POST /api/v1/iot/room-status`) payload & fallback offline
- Pipeline `process_frame` & `register_from_image_bytes` end-to-end dengan embedder mock
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np
import pytest

FACE_DIR = Path(__file__).resolve().parents[1]
if str(FACE_DIR) not in sys.path:
    sys.path.insert(0, str(FACE_DIR))

from backend_trigger import BackendIoTTrigger
from config import FaceRecognitionConfig
from embedder import (
    EMBEDDING_DIM,
    DetectedFace,
    cosine_distance,
    cosine_similarity,
    normalize_embedding,
)
from repository import (
    ActiveScheduleInfo,
    HybridFaceRepository,
    RegisteredFace,
    find_best_match,
    parse_pgvector,
)
from run_pipeline import FaceRecognitionRuntime
from state_tracker import ClassroomPresenceTracker


def _unit_vec(seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    vec = rng.standard_normal(EMBEDDING_DIM).astype(np.float32)
    return normalize_embedding(vec)


def test_embedding_normalization_and_cosine_metrics():
    v1 = _unit_vec(1)
    v2 = _unit_vec(2)

    assert v1.shape == (128,)
    assert pytest.approx(float(np.linalg.norm(v1)), abs=1e-5) == 1.0
    assert pytest.approx(cosine_similarity(v1, v1), abs=1e-5) == 1.0
    assert pytest.approx(cosine_distance(v1, v1), abs=1e-5) == 0.0
    assert cosine_similarity(v1, -v1) == pytest.approx(-1.0, abs=1e-5)
    assert cosine_similarity(v1, v2) < 0.4

    with pytest.raises(ValueError):
        normalize_embedding([0.1, 0.2, 0.3])  # Bukan 128 dimensi


def test_parse_pgvector_string_and_list():
    v = _unit_vec(7)
    pg_str = "[" + ",".join(f"{x:.6f}" for x in v.tolist()) + "]"

    parsed_str = parse_pgvector(pg_str)
    parsed_list = parse_pgvector(v.tolist())

    assert len(parsed_str) == 128
    assert len(parsed_list) == 128
    assert cosine_similarity(parsed_str, parsed_list) > 0.9999


def test_multi_lecturer_matching_and_unknown_rejection(tmp_path: Path):
    repo = HybridFaceRepository(storage_mode="local", storage_dir=tmp_path)
    vec_dosen_a = _unit_vec(101)
    vec_dosen_b = _unit_vec(202)
    vec_mahasiswa = _unit_vec(303)

    rec_a = repo.register_face(
        id_dosen="dosen-01",
        nama_dosen="Dr. Siti Aminah",
        embedding=vec_dosen_a,
        label="depan",
        room_id="R-301",
        lecture_id="L-101",
    )
    rec_b = repo.register_face(
        id_dosen="dosen-02",
        nama_dosen="Dr. Rina Wulandari",
        embedding=vec_dosen_b,
        label="depan",
        room_id="R-301",
        lecture_id="L-103",
    )

    loaded = repo.load_active_faces()
    assert len(loaded) == 2
    assert repo.last_load_source == "local"

    # Wajah Dosen A sedikit noise tetap cocok ke Dosen A
    noisy_a = normalize_embedding(vec_dosen_a + 0.05 * _unit_vec(999))
    match_a = find_best_match(noisy_a, loaded, match_threshold=0.42)
    assert match_a.is_match is True
    assert match_a.matched_face is not None
    assert match_a.matched_face.id_dosen == rec_a.id_dosen

    # Wajah Dosen B cocok ke Dosen B (bukan A)
    match_b = find_best_match(vec_dosen_b, loaded, match_threshold=0.42)
    assert match_b.is_match is True
    assert match_b.matched_face is not None
    assert match_b.matched_face.id_dosen == rec_b.id_dosen

    # Wajah mahasiswa tidak terdaftar -> UNKNOWN
    match_unk = find_best_match(vec_mahasiswa, loaded, match_threshold=0.42)
    assert match_unk.is_match is False
    assert match_unk.matched_face is None

    # Hapus 1 record dan verifikasi
    assert repo.delete_face(rec_a.id_face) is True
    assert len(repo.load_active_faces()) == 1


def test_state_tracker_debouncing_and_grace_period():
    dosen = RegisteredFace(
        id_dosen="dosen-01",
        nama_dosen="Dr. Siti Aminah",
        embedding=_unit_vec(11).tolist(),
        room_id="R-301",
        lecture_id="L-101",
    )
    tracker = ClassroomPresenceTracker(
        room_id="R-301",
        default_lecture_id="L-101",
        confirm_frames=3,
        grace_period_seconds=10.0,
    )

    # Frame 1 & 2 belum boleh memicu ACTIVE (debouncing)
    assert tracker.observe(dosen, similarity=0.75, now=100.0) is None
    assert tracker.is_class_active is False
    assert tracker.observe(dosen, similarity=0.76, now=101.0) is None
    assert tracker.is_class_active is False

    # Frame 3 berturut-turut -> CLASS_STARTED!
    ev_start = tracker.observe(dosen, similarity=0.78, now=102.0)
    assert ev_start is not None
    assert ev_start.action == "CLASS_STARTED"
    assert ev_start.is_active is True
    assert ev_start.lecturer_detected is True
    assert ev_start.room_id == "R-301"
    assert ev_start.lecture_id == "L-101"
    assert tracker.is_class_active is True

    # Dosen tetap ada -> tidak mengirim event duplikat
    assert tracker.observe(dosen, similarity=0.74, now=105.0) is None

    # Dosen keluar frame 6 detik (< 10 detik grace period) -> kelas tetap ACTIVE
    assert tracker.observe(None, now=111.0) is None
    assert tracker.is_class_active is True
    snap = tracker.snapshot(now=111.0)
    assert snap.grace_remaining_seconds == pytest.approx(4.0, abs=0.2)

    # Dosen tidak kembali setelah 10+ detik -> CLASS_ENDED!
    ev_end = tracker.observe(None, now=116.0)
    assert ev_end is not None
    assert ev_end.action == "CLASS_ENDED"
    assert ev_end.is_active is False
    assert ev_end.lecturer_detected is False
    assert tracker.is_class_active is False


def test_state_tracker_schedule_validation_blocks_wrong_lecturer():
    dosen_a = RegisteredFace(
        id_dosen="dosen-01",
        nama_dosen="Dr. Siti Aminah",
        embedding=_unit_vec(1).tolist(),
    )
    dosen_b = RegisteredFace(
        id_dosen="dosen-02",
        nama_dosen="Dr. Rina Wulandari",
        embedding=_unit_vec(2).tolist(),
    )
    schedule_a = ActiveScheduleInfo(
        room_id="R-301",
        lecture_id="L-101",
        id_dosen="dosen-01",
        nama_dosen="Dr. Siti Aminah",
    )
    tracker = ClassroomPresenceTracker(
        room_id="R-301",
        confirm_frames=1,
        validate_schedule=True,
    )

    # Dosen B masuk di jam jadwal Dosen A -> DITOLAK
    assert tracker.observe(dosen_b, similarity=0.80, now=10.0, active_schedule=schedule_a) is None
    assert tracker.is_class_active is False

    # Tidak ada jadwal aktif -> DITOLAK
    assert tracker.observe(dosen_a, similarity=0.80, now=11.0, active_schedule=None) is None
    assert tracker.is_class_active is False

    # Dosen A di jam jadwal Dosen A -> DITERIMA!
    ev = tracker.observe(dosen_a, similarity=0.82, now=12.0, active_schedule=schedule_a)
    assert ev is not None
    assert ev.action == "CLASS_STARTED"
    assert ev.lecture_id == "L-101"


def test_backend_iot_trigger_payload_and_dry_run():
    dosen = RegisteredFace(
        id_dosen="dosen-01",
        nama_dosen="Dr. Siti Aminah",
        embedding=_unit_vec(5).tolist(),
        room_id="R-301",
        lecture_id="L-101",
    )
    tracker = ClassroomPresenceTracker(confirm_frames=1)
    event = tracker.observe(dosen, similarity=0.81, now=1.0)
    assert event is not None

    trigger = BackendIoTTrigger(
        backend_api_url="http://127.0.0.1:8000",
        dry_run=True,
    )
    payload = trigger.build_payload(event)
    assert payload == {
        "room_id": "R-301",
        "lecture_id": "L-101",
        "is_active": True,
        "lecturer_detected": True,
    }

    log = trigger.send_event(event)
    assert log.delivery_status == "simulated"
    assert len(trigger.get_recent_logs()) == 1


def test_runtime_register_and_process_frame_with_mock_embedder(tmp_path: Path, monkeypatch):
    cfg = FaceRecognitionConfig(
        engine="opencv_sface",
        storage_mode="local",
        storage_dir=tmp_path / "storage",
        models_dir=tmp_path / "models",
        confirm_frames=2,
        backend_dry_run=True,
        room_id="R-301",
        default_lecture_id="L-101",
    )
    runtime = FaceRecognitionRuntime(cfg)
    vec_galih = _unit_vec(55)

    fake_face = DetectedFace(
        x=50, y=50, w=120, h=120, confidence=0.98, embedding=vec_galih
    )
    monkeypatch.setattr(runtime.embedder, "ensure_models_ready", lambda: {"engine": "mock"})
    monkeypatch.setattr(runtime.embedder, "detect_and_embed", lambda frame: [fake_face])

    runtime.initialize()
    assert len(runtime.known_faces) == 0

    # Buat dummy JPEG bytes untuk menguji register_from_image_bytes
    dummy_img = np.full((240, 320, 3), 180, dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", dummy_img)
    assert ok

    rec = runtime.register_from_image_bytes(
        image_bytes=buf.tobytes(),
        id_dosen="dosen-01",
        nama_dosen="Dr. Siti Aminah",
        label="depan",
        lecture_id="L-101",
    )
    assert rec.display_name == "Dr. Siti Aminah"
    assert len(runtime.known_faces) == 1

    # Proses 2 frame berturut-turut -> CLASS_STARTED!
    dets1, ev1 = runtime.process_frame(dummy_img)
    assert len(dets1) == 1
    assert dets1[0].is_match is True
    assert ev1 is None

    dets2, ev2 = runtime.process_frame(dummy_img)
    assert dets2[0].label == "Dr. Siti Aminah"
    assert ev2 is not None
    assert ev2.action == "CLASS_STARTED"

    # Overlay rendering & status payload berjalan tanpa error
    overlay = runtime.draw_overlay(dummy_img)
    assert overlay.shape == dummy_img.shape
    status = runtime.get_status_payload()
    assert status["tracker"]["is_class_active"] is True
    assert status["tracker"]["devices"]["AC"] is True
