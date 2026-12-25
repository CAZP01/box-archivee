"""
Hybrid Face Embedding & Schedule Repository untuk Box Archive.

Selaras 100% dengan skema Supabase milik tim database (`supabase/schema/`):
- `01_data_master.sql`       -> `dosen`, `ruangan`
- `03_jadwal_kuliah.sql`     -> `jadwal_kuliah`
- `07_pertemuan_kuliah.sql`  -> `pertemuan_kuliah`
- `09_face_recognition.sql`  -> `public.face_embeddings (VECTOR(128))`

Mendukung 3 mode penyimpanan (`FACE_STORAGE_MODE`):
- `auto`     : Pakai Supabase bila kredensial valid & online (+ simpan salinan mirror lokal
               untuk jaga-jaga bila Wi-Fi pameran putus); jika belum ada kredensial Supabase,
               otomatis memakai penyimpanan JSON lokal (`face_recognition/storage/local_embeddings.json`).
- `supabase` : Wajib terhubung ke Supabase `public.face_embeddings`.
- `local`    : 100% offline dari file JSON lokal (cocok untuk demo pameran tanpa internet).
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, Field, field_validator

try:
    from .embedder import EMBEDDING_DIM, cosine_distance, cosine_similarity, normalize_embedding
except ImportError:
    from embedder import EMBEDDING_DIM, cosine_distance, cosine_similarity, normalize_embedding

LOGGER = logging.getLogger(__name__)

INDONESIAN_DAYS = {
    0: "Senin",
    1: "Selasa",
    2: "Rabu",
    3: "Kamis",
    4: "Jumat",
    5: "Sabtu",
    6: "Minggu",
}


class RegisteredFace(BaseModel):
    """Satu record embedding wajah dosen terdaftar (128-dim SFace)."""

    id_face: str = Field(default_factory=lambda: str(uuid.uuid4()))
    id_dosen: str = Field(..., min_length=1)
    nama_dosen: str = Field(default="")
    label: str = Field(default="depan")
    embedding: list[float]
    model_name: str = "SFace"
    room_id: str = ""
    lecture_id: str = ""
    is_active: bool = True
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    source: Literal["supabase", "local"] = "local"

    @field_validator("embedding")
    @classmethod
    def _validate_dim(cls, value: list[float]) -> list[float]:
        normed = normalize_embedding(value)
        return [float(x) for x in normed.tolist()]

    @property
    def display_name(self) -> str:
        if self.nama_dosen.strip():
            return self.nama_dosen.strip()
        if self.label.strip():
            return self.label.strip()
        return self.id_dosen


class FaceMatchResult(BaseModel):
    """Hasil pencocokan satu wajah terdeteksi terhadap seluruh embedding dosen aktif."""

    is_match: bool
    similarity: float
    distance: float
    threshold: float
    matched_face: RegisteredFace | None = None


class ActiveScheduleInfo(BaseModel):
    """Informasi jadwal & pertemuan aktif pada suatu ruangan."""

    room_id: str
    id_jadwal: str = ""
    lecture_id: str = ""
    id_dosen: str = ""
    nama_dosen: str = ""
    topik: str = ""
    hari: str = ""
    jam_mulai: str = ""
    jam_selesai: str = ""


def parse_pgvector(raw_embedding: Any) -> list[float]:
    """Konversi nilai kolom `VECTOR(128)` dari Supabase (string '[...]' atau list) ke list float."""
    if isinstance(raw_embedding, str):
        stripped = raw_embedding.strip().strip("[]")
        if not stripped:
            raise ValueError("String embedding kosong.")
        arr = np.fromstring(stripped, sep=",", dtype=np.float32)
        return [float(x) for x in normalize_embedding(arr).tolist()]
    return [float(x) for x in normalize_embedding(raw_embedding).tolist()]


def _is_valid_uuid(value: str) -> bool:
    try:
        uuid.UUID(value.strip())
        return True
    except Exception:
        return False


def find_best_match(
    query_embedding: np.ndarray | list[float],
    known_faces: list[RegisteredFace],
    *,
    match_threshold: float = 0.42,
) -> FaceMatchResult:
    """Cari dosen dengan Cosine Similarity tertinggi terhadap query embedding 128-dim."""
    if not known_faces:
        return FaceMatchResult(
            is_match=False,
            similarity=0.0,
            distance=1.0,
            threshold=match_threshold,
            matched_face=None,
        )

    best_face: RegisteredFace | None = None
    best_sim = -1.0

    for face in known_faces:
        if not face.is_active:
            continue
        sim = cosine_similarity(query_embedding, face.embedding)
        if sim > best_sim:
            best_sim = sim
            best_face = face

    if best_face is None:
        return FaceMatchResult(
            is_match=False,
            similarity=0.0,
            distance=1.0,
            threshold=match_threshold,
            matched_face=None,
        )

    distance = cosine_distance(query_embedding, best_face.embedding)
    is_match = best_sim >= match_threshold
    return FaceMatchResult(
        is_match=is_match,
        similarity=round(best_sim, 4),
        distance=round(distance, 4),
        threshold=match_threshold,
        matched_face=best_face if is_match else None,
    )


class HybridFaceRepository:
    """
    Pengelola data wajah dosen (Supabase `public.face_embeddings` + Lokal JSON offline).
    """

    def __init__(
        self,
        *,
        storage_mode: Literal["auto", "supabase", "local"] = "auto",
        storage_dir: Path | str | None = None,
        supabase_url: str = "",
        supabase_key: str = "",
        model_name: str = "SFace",
    ) -> None:
        self.storage_mode = storage_mode
        self.storage_dir = Path(
            storage_dir or (Path(__file__).resolve().parent / "storage")
        ).resolve()
        self.supabase_url = supabase_url.strip()
        self.supabase_key = supabase_key.strip()
        self.model_name = model_name
        self._supabase_client: Any = None
        self.last_load_source: str = "none"

    @property
    def local_file(self) -> Path:
        return self.storage_dir / "local_embeddings.json"

    @property
    def mirror_file(self) -> Path:
        return self.storage_dir / "supabase_mirror_embeddings.json"

    def _get_supabase_client(self) -> Any:
        if not self.supabase_url or not self.supabase_key:
            return None
        if self._supabase_client is not None:
            return self._supabase_client
        try:
            from supabase import create_client  # type: ignore[import-not-found]
        except Exception:
            return None
        self._supabase_client = create_client(self.supabase_url, self.supabase_key)
        return self._supabase_client

    def _read_json_faces(self, path: Path) -> list[RegisteredFace]:
        if not path.is_file():
            return []
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            LOGGER.warning("Gagal membaca file embedding %s: %s", path, exc)
            return []
        if not isinstance(raw, list):
            return []

        faces: list[RegisteredFace] = []
        for item in raw:
            try:
                face = RegisteredFace.model_validate(item)
                if face.is_active and face.model_name.lower() == self.model_name.lower():
                    faces.append(face)
            except Exception as exc:
                LOGGER.warning("Lewati record embedding tidak valid: %s", exc)
        return faces

    def _write_json_faces(self, path: Path, faces: list[RegisteredFace]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(".json.tmp")
        payload = [face.model_dump(mode="json") for face in faces]
        try:
            tmp_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            tmp_path.replace(path)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    def _load_from_supabase(self) -> list[RegisteredFace]:
        client = self._get_supabase_client()
        if client is None:
            raise RuntimeError(
                "Supabase belum dikonfigurasi (SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY) "
                "atau paket `supabase` belum terpasang."
            )

        emb_resp = (
            client.table("face_embeddings")
            .select("id_face, id_dosen, embedding, model_name, label, is_active, created_at")
            .eq("is_active", True)
            .eq("model_name", self.model_name)
            .execute()
        )
        rows = getattr(emb_resp, "data", None) or []

        # Ambil peta nama dosen dari tabel `dosen` agar overlay UI menampilkan nama lengkap
        dosen_names: dict[str, str] = {}
        try:
            dosen_resp = client.table("dosen").select("id_dosen, nama_dosen").execute()
            for d_row in getattr(dosen_resp, "data", None) or []:
                dosen_names[str(d_row["id_dosen"])] = str(d_row.get("nama_dosen") or "")
        except Exception as exc:
            LOGGER.debug("Tidak dapat memuat nama dosen dari Supabase: %s", exc)

        faces: list[RegisteredFace] = []
        for row in rows:
            try:
                vec = parse_pgvector(row["embedding"])
                id_dosen = str(row["id_dosen"])
                faces.append(
                    RegisteredFace(
                        id_face=str(row.get("id_face") or uuid.uuid4()),
                        id_dosen=id_dosen,
                        nama_dosen=dosen_names.get(id_dosen, ""),
                        label=str(row.get("label") or dosen_names.get(id_dosen, "dosen")),
                        embedding=vec,
                        model_name=str(row.get("model_name") or self.model_name),
                        is_active=bool(row.get("is_active", True)),
                        created_at=str(
                            row.get("created_at")
                            or datetime.now(timezone.utc).isoformat()
                        ),
                        source="supabase",
                    )
                )
            except Exception as exc:
                LOGGER.warning("Lewati baris face_embeddings tidak valid: %s", exc)

        return faces

    def load_active_faces(self) -> list[RegisteredFace]:
        """
        Muat seluruh embedding dosen aktif sesuai `storage_mode`.
        Pada mode `auto`: gabungkan Supabase (jika tersedia) + simpan mirror offline,
        atau langsung baca lokal JSON bila offline / tanpa kredensial Supabase.
        """
        if self.storage_mode == "local":
            faces = self._read_json_faces(self.local_file)
            self.last_load_source = "local"
            return faces

        if self.storage_mode == "supabase":
            faces = self._load_from_supabase()
            self._write_json_faces(self.mirror_file, faces)
            self.last_load_source = "supabase"
            return faces

        # Mode `auto`: coba Supabase dulu, gabung/fallback dengan lokal agar aman offline
        local_faces = self._read_json_faces(self.local_file)
        try:
            if self._get_supabase_client() is not None:
                sb_faces = self._load_from_supabase()
                self._write_json_faces(self.mirror_file, sb_faces)
                if sb_faces:
                    # Sertakan juga local_faces yang id_face-nya belum ada di Supabase
                    seen = {f.id_face for f in sb_faces}
                    merged = list(sb_faces) + [f for f in local_faces if f.id_face not in seen]
                    self.last_load_source = "supabase+local" if local_faces else "supabase"
                    return merged
        except Exception as exc:
            LOGGER.warning(
                "Supabase tidak dapat diakses (%s); memakai penyimpanan/mirror lokal offline.",
                exc,
            )

        if local_faces:
            self.last_load_source = "local"
            return local_faces

        mirror_faces = self._read_json_faces(self.mirror_file)
        if mirror_faces:
            self.last_load_source = "supabase_mirror_offline"
            return mirror_faces

        self.last_load_source = "local_empty"
        return []

    def register_face(
        self,
        *,
        id_dosen: str,
        nama_dosen: str,
        embedding: np.ndarray | list[float],
        label: str = "depan",
        room_id: str = "",
        lecture_id: str = "",
        sync_supabase: bool = True,
    ) -> RegisteredFace:
        """
        Daftarkan embedding wajah dosen 128-dim.
        Otomatis tersimpan ke `local_embeddings.json`, dan ke tabel Supabase
        `public.face_embeddings` apabila kredensial aktif serta `id_dosen` berformat UUID.
        """
        normed = [float(x) for x in normalize_embedding(embedding).tolist()]
        record = RegisteredFace(
            id_dosen=id_dosen.strip(),
            nama_dosen=nama_dosen.strip() or label.strip() or id_dosen.strip(),
            label=label.strip() or "depan",
            embedding=normed,
            model_name=self.model_name,
            room_id=room_id.strip(),
            lecture_id=lecture_id.strip(),
            is_active=True,
            source="local",
        )

        # 1. Coba simpan ke Supabase bila diminta & tersedia
        saved_to_supabase = False
        if sync_supabase and self.storage_mode in ("auto", "supabase"):
            client = self._get_supabase_client()
            if client is not None:
                if not _is_valid_uuid(record.id_dosen):
                    if self.storage_mode == "supabase":
                        raise ValueError(
                            "Mode Supabase memerlukan `id_dosen` berformat UUID sesuai tabel `public.dosen`."
                        )
                    LOGGER.info(
                        "id_dosen='%s' bukan UUID; disimpan di storage lokal (bukan Supabase).",
                        record.id_dosen,
                    )
                else:
                    try:
                        insert_payload = {
                            "id_dosen": record.id_dosen,
                            "embedding": record.embedding,
                            "model_name": record.model_name,
                            "label": record.label,
                            "is_active": True,
                        }
                        resp = (
                            client.table("face_embeddings")
                            .insert(insert_payload)
                            .execute()
                        )
                        rows = getattr(resp, "data", None) or []
                        if rows and rows[0].get("id_face"):
                            record = record.model_copy(
                                update={
                                    "id_face": str(rows[0]["id_face"]),
                                    "source": "supabase",
                                }
                            )
                        else:
                            record = record.model_copy(update={"source": "supabase"})
                        saved_to_supabase = True
                    except Exception as exc:
                        if self.storage_mode == "supabase":
                            raise
                        LOGGER.warning(
                            "Gagal menyimpan ke Supabase (%s); fallback simpan ke lokal JSON.",
                            exc,
                        )

        # 2. Selalu simpan ke storage lokal agar siap demo offline pameran
        if not saved_to_supabase or self.storage_mode != "supabase":
            existing = self._read_json_faces(self.local_file)
            existing = [f for f in existing if f.id_face != record.id_face]
            existing.append(record)
            self._write_json_faces(self.local_file, existing)

        return record

    def delete_face(self, id_face: str) -> bool:
        """Hapus satu record wajah berdasarkan `id_face` (lokal & Supabase jika aktif)."""
        removed = False
        existing = self._read_json_faces(self.local_file)
        filtered = [f for f in existing if f.id_face != id_face]
        if len(filtered) != len(existing):
            self._write_json_faces(self.local_file, filtered)
            removed = True

        if self.storage_mode in ("auto", "supabase") and _is_valid_uuid(id_face):
            client = self._get_supabase_client()
            if client is not None:
                try:
                    client.table("face_embeddings").delete().eq(
                        "id_face", id_face
                    ).execute()
                    removed = True
                except Exception as exc:
                    LOGGER.warning("Gagal menghapus id_face di Supabase: %s", exc)

        return removed

    def list_supabase_lecturers(self) -> list[dict[str, str]]:
        """Ambil daftar dosen dari tabel Supabase `public.dosen` (untuk dropdown/CLI)."""
        client = self._get_supabase_client()
        if client is None:
            return []
        try:
            resp = client.table("dosen").select("id_dosen, nidn, nama_dosen").execute()
            return [
                {
                    "id_dosen": str(row.get("id_dosen", "")),
                    "nidn": str(row.get("nidn") or ""),
                    "nama_dosen": str(row.get("nama_dosen") or ""),
                }
                for row in (getattr(resp, "data", None) or [])
            ]
        except Exception as exc:
            LOGGER.debug("Tidak dapat mengambil daftar dosen Supabase: %s", exc)
            return []

    def get_active_schedule_for_room(
        self,
        room_id: str,
        *,
        now: datetime | None = None,
    ) -> ActiveScheduleInfo | None:
        """
        Cek jadwal aktif di Supabase (`ruangan` -> `jadwal_kuliah` -> `pertemuan_kuliah`)
        untuk validasi bahwa dosen terdeteksi memang mengajar di ruangan ini sekarang.
        """
        client = self._get_supabase_client()
        if client is None:
            return None

        current = now or datetime.now()
        hari_ini = INDONESIAN_DAYS.get(current.weekday(), "Senin")
        jam_sekarang = current.strftime("%H:%M:%S")
        tanggal_ini = current.strftime("%Y-%m-%d")

        try:
            # Cari ruangan berdasarkan kode_ruangan atau id_ruangan
            ruang_query = client.table("ruangan").select("id_ruangan, kode_ruangan")
            if _is_valid_uuid(room_id):
                ruang_resp = ruang_query.eq("id_ruangan", room_id).limit(1).execute()
            else:
                ruang_resp = ruang_query.eq("kode_ruangan", room_id).limit(1).execute()
            ruang_rows = getattr(ruang_resp, "data", None) or []
            if not ruang_rows:
                return None

            id_ruangan = str(ruang_rows[0]["id_ruangan"])
            jadwal_resp = (
                client.table("jadwal_kuliah")
                .select("id_jadwal, id_dosen, hari, jam_mulai, jam_selesai")
                .eq("id_ruangan", id_ruangan)
                .eq("hari", hari_ini)
                .lte("jam_mulai", jam_sekarang)
                .gte("jam_selesai", jam_sekarang)
                .limit(1)
                .execute()
            )
            jadwal_rows = getattr(jadwal_resp, "data", None) or []
            if not jadwal_rows:
                return None

            jadwal = jadwal_rows[0]
            id_jadwal = str(jadwal["id_jadwal"])
            id_dosen = str(jadwal["id_dosen"])

            # Ambil pertemuan_kuliah untuk tanggal hari ini (sebagai lecture_id)
            lecture_id = id_jadwal
            topik = ""
            pert_resp = (
                client.table("pertemuan_kuliah")
                .select("id_pertemuan, topik, status")
                .eq("id_jadwal", id_jadwal)
                .eq("tanggal_pertemuan", tanggal_ini)
                .limit(1)
                .execute()
            )
            pert_rows = getattr(pert_resp, "data", None) or []
            if pert_rows:
                lecture_id = str(pert_rows[0]["id_pertemuan"])
                topik = str(pert_rows[0].get("topik") or "")

            nama_dosen = ""
            dosen_resp = (
                client.table("dosen")
                .select("nama_dosen")
                .eq("id_dosen", id_dosen)
                .limit(1)
                .execute()
            )
            dosen_rows = getattr(dosen_resp, "data", None) or []
            if dosen_rows:
                nama_dosen = str(dosen_rows[0].get("nama_dosen") or "")

            return ActiveScheduleInfo(
                room_id=room_id,
                id_jadwal=id_jadwal,
                lecture_id=lecture_id,
                id_dosen=id_dosen,
                nama_dosen=nama_dosen,
                topik=topik,
                hari=hari_ini,
                jam_mulai=str(jadwal.get("jam_mulai") or ""),
                jam_selesai=str(jadwal.get("jam_selesai") or ""),
            )
        except Exception as exc:
            LOGGER.debug("Validasi jadwal Supabase dilewati: %s", exc)
            return None
