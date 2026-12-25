"""
Client HTTP Trigger ke Backend FastAPI (`POST /api/v1/iot/room-status`).

Payload 100% sesuai kontrak `apps/backend/schema/iot.py` (`RoomStatusUpdate`):
{
  "room_id": "R-301",
  "lecture_id": "L-101",
  "is_active": true,
  "lecturer_detected": true
}

Mendukung mode simulasi/offline otomatis sehingga demo Face Recognition di pameran
kampus tetap berjalan mulus meskipun server FastAPI atau MQTT broker belum dinyalakan.
"""

from __future__ import annotations

import logging
import threading
from collections import deque
from datetime import datetime, timezone
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field

try:
    from .state_tracker import StateTransitionEvent
except ImportError:
    from state_tracker import StateTransitionEvent

LOGGER = logging.getLogger(__name__)


class TriggerLogEntry(BaseModel):
    """Catatan satu pengiriman sinyal ke endpoint `/api/v1/iot/room-status`."""

    timestamp_utc: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    action: str
    endpoint: str
    payload: dict[str, Any]
    delivery_status: Literal["sent", "simulated", "offline_simulated", "http_error"]
    http_status: int | None = None
    response_message: str = ""
    nama_dosen: str = ""
    reason: str = ""


class BackendIoTTrigger:
    """Pengirim sinyal status kelas ke FastAPI Backend + log event thread-safe."""

    def __init__(
        self,
        *,
        backend_api_url: str = "http://localhost:8000",
        timeout_seconds: float = 4.0,
        dry_run: bool = False,
        max_logs: int = 30,
    ) -> None:
        self.backend_api_url = backend_api_url.rstrip("/")
        self.timeout_seconds = max(0.5, float(timeout_seconds))
        self.dry_run = bool(dry_run)
        self._logs: deque[TriggerLogEntry] = deque(maxlen=max_logs)
        self._lock = threading.Lock()

    @property
    def endpoint_url(self) -> str:
        return f"{self.backend_api_url}/api/v1/iot/room-status"

    def build_payload(self, event: StateTransitionEvent) -> dict[str, Any]:
        """Bangun payload JSON persis sesuai `RoomStatusUpdate` di `apps/backend/schema/iot.py`."""
        return {
            "room_id": event.room_id,
            "lecture_id": event.lecture_id,
            "is_active": event.is_active,
            "lecturer_detected": event.lecturer_detected,
        }

    def send_event(self, event: StateTransitionEvent) -> TriggerLogEntry:
        """Kirim event perubahan status ke Backend FastAPI (aman terhadap offline/timeout)."""
        payload = self.build_payload(event)

        if self.dry_run:
            msg = (
                "Mode simulasi (BACKEND_DRY_RUN=true): AC, Lampu, Proyektor, & Rekam "
                + ("ON." if event.is_active else "OFF.")
            )
            entry = TriggerLogEntry(
                action=event.action,
                endpoint=self.endpoint_url,
                payload=payload,
                delivery_status="simulated",
                response_message=msg,
                nama_dosen=event.nama_dosen,
                reason=event.reason,
            )
            self._append_log(entry)
            LOGGER.info("[SIMULASI IoT] %s -> %s", event.action, payload)
            return entry

        try:
            resp = httpx.post(
                self.endpoint_url,
                json=payload,
                timeout=self.timeout_seconds,
            )
            if 200 <= resp.status_code < 300:
                try:
                    body = resp.json()
                    resp_msg = str(body.get("message") or body)
                except Exception:
                    resp_msg = resp.text.strip() or "OK"
                entry = TriggerLogEntry(
                    action=event.action,
                    endpoint=self.endpoint_url,
                    payload=payload,
                    delivery_status="sent",
                    http_status=resp.status_code,
                    response_message=resp_msg,
                    nama_dosen=event.nama_dosen,
                    reason=event.reason,
                )
                LOGGER.info(
                    "[Backend IoT] %s berhasil (HTTP %d): %s",
                    event.action,
                    resp.status_code,
                    resp_msg,
                )
            else:
                entry = TriggerLogEntry(
                    action=event.action,
                    endpoint=self.endpoint_url,
                    payload=payload,
                    delivery_status="http_error",
                    http_status=resp.status_code,
                    response_message=resp.text[:200],
                    nama_dosen=event.nama_dosen,
                    reason=event.reason,
                )
                LOGGER.warning(
                    "[Backend IoT] HTTP %d dari %s: %s",
                    resp.status_code,
                    self.endpoint_url,
                    resp.text[:200],
                )
        except Exception as exc:
            sim_msg = (
                "Backend FastAPI belum aktif — perintah IoT "
                + ("ON (AC/Lampu/Proyektor)" if event.is_active else "OFF")
                + " disimulasikan lokal."
            )
            entry = TriggerLogEntry(
                action=event.action,
                endpoint=self.endpoint_url,
                payload=payload,
                delivery_status="offline_simulated",
                response_message=sim_msg,
                nama_dosen=event.nama_dosen,
                reason=f"{event.reason} (info koneksi: {type(exc).__name__})",
            )
            LOGGER.info("[Offline Simulasi IoT] %s (%s)", sim_msg, type(exc).__name__)

        self._append_log(entry)
        return entry

    def _append_log(self, entry: TriggerLogEntry) -> None:
        with self._lock:
            self._logs.appendleft(entry)

    def get_recent_logs(self, limit: int = 15) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._logs)[: max(1, limit)]
        return [item.model_dump(mode="json") for item in items]
