"""
Live Web Dashboard untuk Face Recognition Pipeline Box Archive.

Menggunakan Python standard library (`http.server.ThreadingHTTPServer`) tanpa dependensi
tambahan — berjalan mulus di Windows bahkan saat memakai `opencv-python-headless`.
Menyediakan:
- Live MJPEG webcam feed (`/video_feed`) dengan kotak deteksi & skor Cosine Similarity
- Status kelas & perangkat IoT real-time (`/api/status`)
- Registrasi wajah dosen 1-klik dari webcam (`/api/register-webcam`) atau upload foto selfie (`/api/register-upload`)
- Manajemen daftar dosen terdaftar & log pengiriman ke Backend `/api/v1/iot/room-status`
"""

from __future__ import annotations

import base64
import json
import logging
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

LOGGER = logging.getLogger(__name__)

_DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Box Archive — Live Face Recognition Smartclass</title>
  <style>
    :root {
      --bg: #0f172a;
      --panel: #1e293b;
      --panel-2: #0b1220;
      --border: #334155;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --ok: #22c55e;
      --warn: #f59e0b;
      --danger: #ef4444;
      --accent: #38bdf8;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
    }
    header {
      padding: 14px 22px;
      border-bottom: 1px solid var(--border);
      background: #0b1220;
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
    }
    header h1 { margin: 0; font-size: 18px; letter-spacing: 0.2px; }
    .pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 600;
      background: #1e293b;
      border: 1px solid var(--border);
      color: var(--muted);
    }
    .pill.ok { background: rgba(34,197,94,0.16); border-color: rgba(34,197,94,0.45); color: #86efac; }
    .pill.idle { background: rgba(148,163,184,0.12); color: #cbd5e1; }
    .grid {
      display: grid;
      grid-template-columns: minmax(320px, 1.45fr) minmax(320px, 1fr);
      gap: 16px;
      padding: 16px 22px 26px;
      max-width: 1440px;
      margin: 0 auto;
    }
    @media (max-width: 960px) { .grid { grid-template-columns: 1fr; } }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px 16px;
      margin-bottom: 16px;
    }
    .card h2 {
      margin: 0 0 10px;
      font-size: 14px;
      text-transform: uppercase;
      letter-spacing: 0.6px;
      color: var(--accent);
    }
    .video-wrap {
      position: relative;
      background: #020617;
      border-radius: 10px;
      overflow: hidden;
      border: 1px solid var(--border);
      aspect-ratio: 16 / 10;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .video-wrap img { width: 100%; height: 100%; object-fit: contain; display: block; }
    .status-banner {
      margin-top: 10px;
      padding: 10px 12px;
      border-radius: 8px;
      font-weight: 600;
      font-size: 14px;
      background: var(--panel-2);
      border: 1px solid var(--border);
    }
    .status-banner.active { border-color: var(--ok); background: rgba(34,197,94,0.14); color: #bbf7d0; }
    .devices {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 8px;
      margin-top: 10px;
    }
    .dev {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 9px 11px;
      border-radius: 8px;
      background: var(--panel-2);
      border: 1px solid var(--border);
      font-size: 13px;
    }
    .dev.on { border-color: rgba(34,197,94,0.5); }
    .dot { width: 9px; height: 9px; border-radius: 50%; background: #475569; display: inline-block; margin-right: 6px; }
    .dev.on .dot { background: var(--ok); box-shadow: 0 0 8px var(--ok); }
    .meta-row { display: flex; flex-wrap: wrap; gap: 12px; font-size: 12.5px; color: var(--muted); margin-top: 8px; }
    .meta-row strong { color: var(--text); }
    label { display: block; font-size: 12px; color: var(--muted); margin: 8px 0 3px; }
    input[type="text"], input[type="file"] {
      width: 100%;
      padding: 8px 10px;
      border-radius: 7px;
      border: 1px solid var(--border);
      background: var(--panel-2);
      color: var(--text);
      font-size: 13px;
    }
    .row2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .btns { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 11px; }
    button {
      cursor: pointer;
      border: none;
      border-radius: 7px;
      padding: 8px 12px;
      font-size: 12.5px;
      font-weight: 600;
      color: #fff;
      background: #0284c7;
    }
    button:hover { filter: brightness(1.1); }
    button.sec { background: #334155; }
    button.ok { background: #16a34a; }
    button.danger { background: #dc2626; }
    button.sm { padding: 4px 8px; font-size: 11.5px; }
    .msg { margin-top: 8px; font-size: 12.5px; color: #7dd3fc; min-height: 18px; }
    .msg.err { color: #fca5a5; }
    .list { max-height: 185px; overflow-y: auto; display: flex; flex-direction: column; gap: 6px; }
    .item {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      background: var(--panel-2);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 7px 10px;
      font-size: 12.5px;
    }
    .item small { color: var(--muted); display: block; font-size: 11px; }
    .log-item {
      background: var(--panel-2);
      border-left: 3px solid var(--accent);
      border-radius: 6px;
      padding: 7px 10px;
      font-size: 12px;
    }
    .log-item.started { border-left-color: var(--ok); }
    .log-item.ended { border-left-color: var(--warn); }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Box Archive — Face Recognition Smartclass (SFace 128-dim)</h1>
    </div>
    <div style="display:flex;gap:8px;flex-wrap:wrap;">
      <span id="badge-engine" class="pill">Engine: ...</span>
      <span id="badge-storage" class="pill">Storage: ...</span>
      <span id="badge-class" class="pill idle">STANDBY</span>
    </div>
  </header>

  <main class="grid">
    <section>
      <div class="card">
        <h2>Live Camera Feed</h2>
        <div class="video-wrap">
          <img src="/video_feed" alt="Live Webcam Feed" />
        </div>
        <div id="status-banner" class="status-banner">Memuat status kamera...</div>
        <div class="meta-row">
          <span>Ruangan: <strong id="m-room">-</strong></span>
          <span>Sesi: <strong id="m-lecture">-</strong></span>
          <span>Dosen Aktif: <strong id="m-dosen">-</strong></span>
          <span>Konfirmasi: <strong id="m-hits">0/3</strong></span>
          <span>FPS: <strong id="m-fps">0</strong></span>
          <span>Kamera:
            <select id="cam-select" onchange="switchCamera(this.value)" style="background:#0b1220;color:#f1f5f9;border:1px solid #334155;border-radius:6px;padding:2px 6px;font-size:12px;">
              <option value="0">Kamera 0 (Default / Bawaan)</option>
              <option value="1">Kamera 1</option>
              <option value="2">Kamera 2</option>
            </select>
          </span>
        </div>
      </div>

      <div class="card">
        <h2>Log Trigger Backend (POST /api/v1/iot/room-status)</h2>
        <div id="log-list" class="list">
          <div class="item"><small>Belum ada perubahan status kelas.</small></div>
        </div>
      </div>
    </section>

    <section>
      <div class="card">
        <h2>Otomasi Perangkat Kelas (IoT)</h2>
        <div class="devices">
          <div id="dev-AC" class="dev"><span><span class="dot"></span>AC Ruangan</span><strong>OFF</strong></div>
          <div id="dev-LIGHTS" class="dev"><span><span class="dot"></span>Lampu Kelas</span><strong>OFF</strong></div>
          <div id="dev-PROJECTOR" class="dev"><span><span class="dot"></span>Proyektor</span><strong>OFF</strong></div>
          <div id="dev-AUDIO_RECORDING" class="dev"><span><span class="dot"></span>Rekam Audio</span><strong>OFF</strong></div>
        </div>
        <div class="btns">
          <button class="danger" onclick="forceEndSession()">Akhiri Sesi Manual (OFF)</button>
          <button class="sec" onclick="reloadFaces()">Reload Embedding</button>
        </div>
      </div>

      <div class="card">
        <h2>Registrasi Wajah Dosen (1 Foto Selfie / Webcam)</h2>
        <label for="f-name">Nama Dosen (contoh: Dr. Siti Aminah)</label>
        <input id="f-name" type="text" placeholder="Dr. Siti Aminah" />

        <div class="row2">
          <div>
            <label for="f-id">ID Dosen (opsional / UUID Supabase)</label>
            <input id="f-id" type="text" placeholder="dosen-01" />
          </div>
          <div>
            <label for="f-lecture">ID Sesi (contoh: L-101)</label>
            <input id="f-lecture" type="text" value="L-101" />
          </div>
        </div>

        <div class="row2">
          <div>
            <label for="f-label">Label Pose</label>
            <input id="f-label" type="text" value="depan" />
          </div>
          <div>
            <label for="f-file">Atau Pilih Foto Selfie (.jpg/.png)</label>
            <input id="f-file" type="file" accept="image/*" />
          </div>
        </div>

        <div class="btns">
          <button class="ok" onclick="registerFromWebcam()">Ambil dari Webcam</button>
          <button onclick="registerFromUpload()">Upload Foto Selfie</button>
        </div>
        <div id="reg-msg" class="msg"></div>
      </div>

      <div class="card">
        <h2>Daftar Dosen Terdaftar (<span id="face-count">0</span>)</h2>
        <div id="face-list" class="list">
          <div class="item"><small>Belum ada wajah dosen terdaftar.</small></div>
        </div>
      </div>
    </section>
  </main>

  <script>
    function escHtml(str) {
      return String(str ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
    }

    function setMsg(text, isErr = false) {
      const el = document.getElementById("reg-msg");
      el.textContent = text;
      el.className = isErr ? "msg err" : "msg";
    }

    function getFormValues() {
      return {
        nama_dosen: document.getElementById("f-name").value.trim(),
        id_dosen: document.getElementById("f-id").value.trim(),
        lecture_id: document.getElementById("f-lecture").value.trim(),
        label: document.getElementById("f-label").value.trim() || "depan",
      };
    }

    async function postJson(url, data) {
      const r = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data || {}),
      });
      const body = await r.json();
      if (!r.ok) throw new Error(body.error || "Permintaan gagal");
      return body;
    }

    async function registerFromWebcam() {
      const v = getFormValues();
      if (!v.nama_dosen && !v.id_dosen) {
        setMsg("Isi Nama Dosen terlebih dahulu.", true);
        return;
      }
      setMsg("Menangkap wajah dari webcam...");
      try {
        const res = await postJson("/api/register-webcam", v);
        setMsg("Berhasil mendaftarkan " + res.nama_dosen + " (" + res.source + ", 128-dim).");
        await refreshStatus();
      } catch (e) {
        setMsg(e.message, true);
      }
    }

    async function registerFromUpload() {
      const v = getFormValues();
      const fileInput = document.getElementById("f-file");
      if (!v.nama_dosen && !v.id_dosen) {
        setMsg("Isi Nama Dosen terlebih dahulu.", true);
        return;
      }
      if (!fileInput.files || !fileInput.files[0]) {
        setMsg("Pilih file foto selfie (.jpg/.png) terlebih dahulu.", true);
        return;
      }
      setMsg("Memproses ekstraksi embedding SFace...");
      const file = fileInput.files[0];
      const reader = new FileReader();
      reader.onload = async () => {
        try {
          const b64 = String(reader.result).split(",")[1];
          const res = await postJson("/api/register-upload", { ...v, image_base64: b64 });
          setMsg("Berhasil mendaftarkan " + res.nama_dosen + " (" + res.source + ", 128-dim).");
          fileInput.value = "";
          await refreshStatus();
        } catch (e) {
          setMsg(e.message, true);
        }
      };
      reader.readAsDataURL(file);
    }

    async function deleteFace(idFace) {
      try {
        await postJson("/api/delete-face", { id_face: idFace });
        setMsg("Data wajah dihapus.");
        await refreshStatus();
      } catch (e) {
        setMsg(e.message, true);
      }
    }

    async function forceEndSession() {
      await postJson("/api/force-end", {});
      await refreshStatus();
    }

    async function switchCamera(camIndex) {
      try {
        await postJson("/api/switch-camera", { camera_source: String(camIndex) });
        setMsg("Berpindah ke Kamera " + camIndex + "...");
        await refreshStatus();
      } catch (e) {
        setMsg(e.message, true);
      }
    }

    async function reloadFaces() {
      const res = await postJson("/api/reload", {});
      setMsg("Embedding dimuat ulang (" + res.count + " sampel aktif).");
      await refreshStatus();
    }

    async function refreshStatus() {
      try {
        const r = await fetch("/api/status");
        const s = await r.json();
        const t = s.tracker;

        document.getElementById("badge-engine").textContent = "Engine: " + s.engine;
        document.getElementById("badge-storage").textContent = "Storage: " + s.storage_source;

        const clsBadge = document.getElementById("badge-class");
        clsBadge.textContent = t.is_class_active ? "KELAS AKTIF" : "STANDBY";
        clsBadge.className = t.is_class_active ? "pill ok" : "pill idle";

        const banner = document.getElementById("status-banner");
        banner.textContent = t.status_message;
        banner.className = t.is_class_active ? "status-banner active" : "status-banner";

        document.getElementById("m-room").textContent = t.room_id;
        document.getElementById("m-lecture").textContent = t.lecture_id;
        document.getElementById("m-dosen").textContent = t.active_lecturer_name || "-";
        document.getElementById("m-hits").textContent = t.pending_hits + "/" + t.confirm_frames;
        document.getElementById("m-fps").textContent = s.fps;
        const camSel = document.getElementById("cam-select");
        if (camSel && s.camera_source !== undefined && camSel.value !== String(s.camera_source)) {
          camSel.value = String(s.camera_source);
        }

        for (const [k, isOn] of Object.entries(t.devices || {})) {
          const el = document.getElementById("dev-" + k);
          if (!el) continue;
          el.className = isOn ? "dev on" : "dev";
          el.querySelector("strong").textContent = isOn ? "ON" : "OFF";
        }

        const faceList = document.getElementById("face-list");
        document.getElementById("face-count").textContent = s.registered_faces.length;
        if (!s.registered_faces.length) {
          faceList.innerHTML = '<div class="item"><small>Belum ada wajah dosen terdaftar. Daftar lewat form di atas!</small></div>';
        } else {
          faceList.innerHTML = s.registered_faces.map((f) =>
            '<div class="item"><div><strong>' + escHtml(f.nama_dosen) + '</strong>' +
            '<small>ID: ' + escHtml(f.id_dosen) + ' · Sesi: ' + escHtml(f.lecture_id || '-') + ' · ' + escHtml(f.label) + ' (' + escHtml(f.source) + ')</small></div>' +
            '<button class="danger sm" data-id="' + escHtml(f.id_face) + '" onclick="deleteFace(this.dataset.id)">Hapus</button></div>'
          ).join("");
        }

        const logList = document.getElementById("log-list");
        if (!s.trigger_logs.length) {
          logList.innerHTML = '<div class="item"><small>Belum ada perubahan status kelas.</small></div>';
        } else {
          logList.innerHTML = s.trigger_logs.map((l) =>
            '<div class="log-item ' + (l.action === "CLASS_STARTED" ? "started" : "ended") + '">' +
            '<strong>' + escHtml(l.action) + '</strong> (' + escHtml(l.delivery_status) + ') — ' + escHtml(l.nama_dosen || '-') +
            '<div style="color:#94a3b8;font-size:11px;margin-top:2px;">' + escHtml(l.response_message) + '</div></div>'
          ).join("");
        }
      } catch (e) {
        console.error(e);
      }
    }

    refreshStatus();
    setInterval(refreshStatus, 700);
  </script>
</body>
</html>
"""


def create_web_server(runtime: Any, *, host: str = "127.0.0.1", port: int = 8090) -> ThreadingHTTPServer:
    """Bangun server HTTP multi-thread untuk live MJPEG stream & kontrol demo."""

    class DashboardHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            LOGGER.debug("HTTP %s", format % args)

        def _send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            if length > 15 * 1024 * 1024:
                raise ValueError("Ukuran upload terlalu besar (maksimal 15 MB).")
            raw = self.rfile.read(length)
            return json.loads(raw.decode("utf-8"))

        def do_GET(self) -> None:
            if self.path in ("/", "/index.html"):
                body = _DASHBOARD_HTML.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if self.path == "/api/status":
                self._send_json(runtime.get_status_payload())
                return

            if self.path == "/video_feed":
                self.send_response(HTTPStatus.OK)
                self.send_header("Age", "0")
                self.send_header("Cache-Control", "no-cache, private")
                self.send_header("Pragma", "no-cache")
                self.send_header(
                    "Content-Type", "multipart/x-mixed-replace; boundary=FRAME"
                )
                self.end_headers()
                try:
                    while runtime.is_running:
                        jpg = runtime.get_latest_jpeg()
                        if jpg:
                            self.wfile.write(b"--FRAME\r\n")
                            self.wfile.write(
                                b"Content-Type: image/jpeg\r\n"
                                + f"Content-Length: {len(jpg)}\r\n\r\n".encode("ascii")
                            )
                            self.wfile.write(jpg)
                            self.wfile.write(b"\r\n")
                        time.sleep(0.05)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass
                return

            self._send_json({"error": "Endpoint tidak ditemukan"}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            try:
                body = self._read_json_body()
                if self.path == "/api/register-webcam":
                    rec = runtime.register_from_webcam(
                        id_dosen=str(body.get("id_dosen") or ""),
                        nama_dosen=str(body.get("nama_dosen") or ""),
                        label=str(body.get("label") or "depan"),
                        lecture_id=str(body.get("lecture_id") or ""),
                    )
                    self._send_json(
                        {
                            "status": "ok",
                            "id_face": rec.id_face,
                            "id_dosen": rec.id_dosen,
                            "nama_dosen": rec.display_name,
                            "source": rec.source,
                        }
                    )
                    return

                if self.path == "/api/register-upload":
                    b64 = str(body.get("image_base64") or "")
                    if not b64:
                        raise ValueError("Data gambar tidak ditemukan.")
                    img_bytes = base64.b64decode(b64)
                    rec = runtime.register_from_image_bytes(
                        image_bytes=img_bytes,
                        id_dosen=str(body.get("id_dosen") or ""),
                        nama_dosen=str(body.get("nama_dosen") or ""),
                        label=str(body.get("label") or "depan"),
                        lecture_id=str(body.get("lecture_id") or ""),
                    )
                    self._send_json(
                        {
                            "status": "ok",
                            "id_face": rec.id_face,
                            "id_dosen": rec.id_dosen,
                            "nama_dosen": rec.display_name,
                            "source": rec.source,
                        }
                    )
                    return

                if self.path == "/api/delete-face":
                    id_face = str(body.get("id_face") or "").strip()
                    if not id_face:
                        raise ValueError("id_face wajib diisi.")
                    ok = runtime.delete_registered_face(id_face)
                    self._send_json({"status": "ok" if ok else "not_found"})
                    return

                if self.path == "/api/reload":
                    count = runtime.reload_faces()
                    self._send_json({"status": "ok", "count": count})
                    return

                if self.path == "/api/force-end":
                    runtime.force_end_session()
                    self._send_json({"status": "ok"})
                    return

                if self.path == "/api/switch-camera":
                    cam_src = str(body.get("camera_source", "0")).strip()
                    switched = runtime.switch_camera(cam_src)
                    self._send_json({"status": "ok", "camera_source": str(switched)})
                    return

                self._send_json({"error": "Endpoint tidak ditemukan"}, HTTPStatus.NOT_FOUND)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
            except Exception as exc:
                LOGGER.exception("Error menangani POST %s", self.path)
                self._send_json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    server = ThreadingHTTPServer((host, port), DashboardHandler)
    server.daemon_threads = True
    return server
