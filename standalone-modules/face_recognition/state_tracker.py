"""
Classroom Presence State Tracker untuk Face Recognition Pipeline Box Archive.

Menangani:
1. Debouncing (`confirm_frames`): mencegah lampu/AC/proyektor menyala hanya karena
   1 frame salah deteksi — dosen harus terverifikasi berturut-turut sejumlah N siklus.
2. Grace Period (`grace_period_seconds`): mencegah kelas langsung dimatikan saat dosen
   menunduk, menulis di papan tulis, atau keluar frame sebentar.
3. Validasi Jadwal Opsional (`validate_schedule`): memastikan dosen yang terdeteksi
   memang sesuai dengan jadwal aktif ruangan (`jadwal_kuliah` / `pertemuan_kuliah`).
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

try:
    from .repository import ActiveScheduleInfo, RegisteredFace
except ImportError:
    from repository import ActiveScheduleInfo, RegisteredFace


class StateTransitionEvent(BaseModel):
    """Event perubahan status kelas yang dikirim ke Backend FastAPI `/api/v1/iot/room-status`."""

    action: Literal["CLASS_STARTED", "CLASS_ENDED"]
    room_id: str
    lecture_id: str
    is_active: bool
    lecturer_detected: bool
    id_dosen: str = ""
    nama_dosen: str = ""
    similarity: float = 0.0
    reason: str = ""
    timestamp_utc: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class TrackerSnapshot(BaseModel):
    """Snapshot status terkini untuk overlay kamera & Web Dashboard."""

    is_class_active: bool
    lecturer_detected_now: bool
    room_id: str
    lecture_id: str
    active_lecturer_id: str | None = None
    active_lecturer_name: str | None = None
    pending_hits: int = 0
    confirm_frames: int = 3
    grace_remaining_seconds: float | None = None
    status_message: str = "Menunggu deteksi dosen..."
    devices: dict[str, bool] = Field(default_factory=dict)


class ClassroomPresenceTracker:
    """
    Finite State Machine (`IDLE` <-> `ACTIVE`) untuk kestabilan trigger smartclass IoT.
    """

    def __init__(
        self,
        *,
        room_id: str = "R-301",
        default_lecture_id: str = "L-101",
        confirm_frames: int = 3,
        grace_period_seconds: float = 15.0,
        validate_schedule: bool = False,
    ) -> None:
        self.room_id = room_id
        self.default_lecture_id = default_lecture_id
        self.confirm_frames = max(1, int(confirm_frames))
        self.grace_period_seconds = max(1.0, float(grace_period_seconds))
        self.validate_schedule = bool(validate_schedule)

        self.is_class_active: bool = False
        self.lecturer_detected_now: bool = False
        self.active_lecturer_id: str | None = None
        self.active_lecturer_name: str | None = None
        self.active_lecture_id: str = default_lecture_id
        self.pending_lecturer_id: str | None = None
        self.pending_hits: int = 0
        self.last_seen_monotonic: float | None = None
        self.status_message: str = "Menunggu kehadiran dosen di depan kamera..."

    def _resolve_room_and_lecture(
        self,
        face: RegisteredFace | None,
        schedule: ActiveScheduleInfo | None,
    ) -> tuple[str, str]:
        room = (
            (schedule.room_id if schedule and schedule.room_id else "")
            or (face.room_id if face and face.room_id else "")
            or self.room_id
        )
        lecture = (
            (schedule.lecture_id if schedule and schedule.lecture_id else "")
            or (face.lecture_id if face and face.lecture_id else "")
            or self.default_lecture_id
        )
        return room, lecture

    def observe(
        self,
        matched_face: RegisteredFace | None,
        *,
        similarity: float = 0.0,
        now: float | None = None,
        active_schedule: ActiveScheduleInfo | None = None,
    ) -> StateTransitionEvent | None:
        """
        Proses satu siklus deteksi wajah dan kembalikan `StateTransitionEvent`
        HANYA ketika status kelas benar-benar berubah (`IDLE -> ACTIVE` atau `ACTIVE -> IDLE`).
        """
        ts = time.monotonic() if now is None else float(now)

        # Validasi jadwal bila diaktifkan
        authorized_face = matched_face
        if matched_face is not None and self.validate_schedule:
            if active_schedule is None:
                authorized_face = None
                self.status_message = (
                    f"{matched_face.display_name} terdeteksi, tetapi tidak ada jadwal kuliah aktif di {self.room_id}."
                )
            elif active_schedule.id_dosen and (
                matched_face.id_dosen != active_schedule.id_dosen
            ):
                authorized_face = None
                self.status_message = (
                    f"{matched_face.display_name} bukan dosen terjadwal untuk sesi aktif di {self.room_id}."
                )

        if authorized_face is not None:
            self.lecturer_detected_now = True
            self.last_seen_monotonic = ts

            if not self.is_class_active:
                if self.pending_lecturer_id == authorized_face.id_dosen:
                    self.pending_hits += 1
                else:
                    self.pending_lecturer_id = authorized_face.id_dosen
                    self.pending_hits = 1

                if self.pending_hits >= self.confirm_frames:
                    resolved_room, resolved_lecture = self._resolve_room_and_lecture(
                        authorized_face, active_schedule
                    )
                    self.is_class_active = True
                    self.room_id = resolved_room
                    self.active_lecture_id = resolved_lecture
                    self.active_lecturer_id = authorized_face.id_dosen
                    self.active_lecturer_name = authorized_face.display_name
                    self.status_message = (
                        f"KELAS AKTIF — Dosen terverifikasi: {authorized_face.display_name}"
                    )
                    return StateTransitionEvent(
                        action="CLASS_STARTED",
                        room_id=self.room_id,
                        lecture_id=self.active_lecture_id,
                        is_active=True,
                        lecturer_detected=True,
                        id_dosen=authorized_face.id_dosen,
                        nama_dosen=authorized_face.display_name,
                        similarity=round(similarity, 4),
                        reason=(
                            f"Dosen {authorized_face.display_name} terkonfirmasi "
                            f"{self.confirm_frames}/{self.confirm_frames} siklus deteksi."
                        ),
                    )

                self.status_message = (
                    f"Memverifikasi {authorized_face.display_name} "
                    f"({self.pending_hits}/{self.confirm_frames})..."
                )
                return None

            # Kelas sudah aktif dan dosen masih terdeteksi
            self.active_lecturer_id = authorized_face.id_dosen
            self.active_lecturer_name = authorized_face.display_name
            self.status_message = (
                f"KELAS AKTIF — {authorized_face.display_name} hadir di ruangan"
            )
            return None

        # Tidak ada dosen valid pada siklus ini
        self.lecturer_detected_now = False

        if not self.is_class_active:
            self.pending_lecturer_id = None
            self.pending_hits = 0
            if matched_face is None:
                self.status_message = "Menunggu kehadiran dosen di depan kamera..."
            return None

        # Kelas sedang aktif -> cek grace period
        elapsed_absent = (
            0.0 if self.last_seen_monotonic is None else max(0.0, ts - self.last_seen_monotonic)
        )
        remaining = max(0.0, self.grace_period_seconds - elapsed_absent)

        if elapsed_absent < self.grace_period_seconds:
            self.status_message = (
                f"KELAS AKTIF (Grace period: {remaining:.0f} dtk) — "
                f"Dosen sementara tidak terlihat di kamera"
            )
            return None

        # Grace period habis -> matikan kelas otomatis
        prev_dosen_id = self.active_lecturer_id or ""
        prev_dosen_name = self.active_lecturer_name or ""
        ended_lecture_id = self.active_lecture_id

        self.is_class_active = False
        self.active_lecturer_id = None
        self.active_lecturer_name = None
        self.pending_lecturer_id = None
        self.pending_hits = 0
        self.last_seen_monotonic = None
        self.status_message = "Kelas selesai — perangkat IoT & rekaman dinonaktifkan."

        return StateTransitionEvent(
            action="CLASS_ENDED",
            room_id=self.room_id,
            lecture_id=ended_lecture_id,
            is_active=False,
            lecturer_detected=False,
            id_dosen=prev_dosen_id,
            nama_dosen=prev_dosen_name,
            similarity=0.0,
            reason=(
                f"Dosen tidak terdeteksi melebihi batas grace period "
                f"({self.grace_period_seconds:.0f} detik)."
            ),
        )

    def force_end(self, reason: str = "Sesi diakhiri secara manual.") -> StateTransitionEvent | None:
        """Paksa akhiri sesi aktif (mis. saat tombol Stop ditekan pada demo)."""
        if not self.is_class_active:
            return None
        prev_id = self.active_lecturer_id or ""
        prev_name = self.active_lecturer_name or ""
        ended_lecture = self.active_lecture_id

        self.is_class_active = False
        self.lecturer_detected_now = False
        self.active_lecturer_id = None
        self.active_lecturer_name = None
        self.pending_lecturer_id = None
        self.pending_hits = 0
        self.last_seen_monotonic = None
        self.status_message = "Sesi dihentikan — menunggu dosen berikutnya..."

        return StateTransitionEvent(
            action="CLASS_ENDED",
            room_id=self.room_id,
            lecture_id=ended_lecture,
            is_active=False,
            lecturer_detected=False,
            id_dosen=prev_id,
            nama_dosen=prev_name,
            similarity=0.0,
            reason=reason,
        )

    def snapshot(self, *, now: float | None = None) -> TrackerSnapshot:
        """Ambil ringkasan status terkini untuk tampilan UI / API status."""
        grace_rem: float | None = None
        if self.is_class_active and not self.lecturer_detected_now and self.last_seen_monotonic is not None:
            ts = time.monotonic() if now is None else float(now)
            grace_rem = round(max(0.0, self.grace_period_seconds - (ts - self.last_seen_monotonic)), 1)

        return TrackerSnapshot(
            is_class_active=self.is_class_active,
            lecturer_detected_now=self.lecturer_detected_now,
            room_id=self.room_id,
            lecture_id=self.active_lecture_id,
            active_lecturer_id=self.active_lecturer_id,
            active_lecturer_name=self.active_lecturer_name,
            pending_hits=self.pending_hits,
            confirm_frames=self.confirm_frames,
            grace_remaining_seconds=grace_rem,
            status_message=self.status_message,
            devices={
                "AC": self.is_class_active,
                "LIGHTS": self.is_class_active,
                "PROJECTOR": self.is_class_active,
                "AUDIO_RECORDING": self.is_class_active,
            },
        )
