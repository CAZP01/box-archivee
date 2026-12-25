from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class ArchiveSummary(BaseModel):
    id: str
    lecture_id: str
    course_name: str
    date: datetime
    main_points: List[str]
    qa_session: List[dict]
    assignments: List[str]


class ArchiveSummaryInput(BaseModel):
    """Ringkasan 3 segmen sesuai keluaran Proses 3.0 (`services/ai_pipeline`)."""

    poin_utama_materi: List[str] = Field(default_factory=list)
    sesi_tanya_jawab: List[str] = Field(default_factory=list)
    tugas: List[str] = Field(default_factory=list)


class AdaptiveRecommendationItem(BaseModel):
    """Satu kartu materi rekomendasi adaptif (selaras dengan UI PWA)."""

    title: str
    desc: str
    link: str
    focus_area: str = ""


class AdaptiveMaterialOut(BaseModel):
    """
    Skema respons distribusi materi adaptif (FR-06 – FR-08).
    Mempertahankan seluruh 5 field awal secara backward-compatible sambil
    menyediakan metadata caching, sumber generasi, dan daftar kartu rekomendasi.
    """

    archive_id: str
    is_present: bool
    material_type: str
    content: str
    links: List[str] = Field(default_factory=list)
    course_name: Optional[str] = None
    lecture_title: Optional[str] = None
    items: List[AdaptiveRecommendationItem] = Field(default_factory=list)
    study_tips: List[str] = Field(default_factory=list)
    cached: bool = False
    source: Literal["gemini", "cache", "fallback_local"] = "gemini"
    model_used: Optional[str] = None
    generated_at_utc: Optional[str] = None
    response_time_seconds: float = 0.0


class RegisterArchiveRequest(BaseModel):
    """Permintaan mendaftarkan arsip perkuliahan (transkrip + ringkasan 3 segmen)."""

    lecture_id: str = Field(..., min_length=1, description="ID unik sesi perkuliahan.")
    transcript: str = Field(
        default="",
        description="Teks transkrip utuh hasil Speech-to-Text (Proses 3.0).",
    )
    summary: ArchiveSummaryInput = Field(
        default_factory=ArchiveSummaryInput,
        description="Ringkasan terstruktur 3 segmen.",
    )
    course_name: str = Field(default="", description="Nama mata kuliah.")
    lecture_title: str = Field(default="", description="Judul/topik pertemuan.")
    pregenerate: bool = Field(
        default=False,
        description=(
            "Jika True, langsung men-generate & menyimpan cache materi adaptif "
            "untuk status Hadir dan Absen."
        ),
    )


class RegisterArchiveResponse(BaseModel):
    """Respons pendaftaran arsip perkuliahan."""

    status: str
    lecture_id: str
    content_fingerprint: str
    pregenerated: bool = False
    hadir_source: Optional[str] = None
    absen_source: Optional[str] = None


class AdaptiveGenerateRequest(BaseModel):
    """
    Permintaan eksplisit untuk men-generate atau pre-warm cache materi adaptif
    (dapat memakai arsip tersimpan maupun menyertakan transkrip/ringkasan langsung).
    """

    lecture_id: str = Field(..., min_length=1, description="ID sesi perkuliahan.")
    is_present: Optional[bool] = Field(
        default=None,
        description=(
            "Kosongkan (null) untuk langsung men-generate KEDUA versi (Hadir & Absen); "
            "isi True/False untuk satu status saja."
        ),
    )
    transcript: Optional[str] = Field(
        default=None,
        description="Transkrip opsional jika ingin langsung generate tanpa registrasi terpisah.",
    )
    summary: Optional[ArchiveSummaryInput] = Field(
        default=None,
        description="Ringkasan 3 segmen opsional.",
    )
    course_name: Optional[str] = None
    lecture_title: Optional[str] = None
    force_refresh: bool = Field(
        default=False,
        description="Jika True, abaikan cache lama dan generate ulang.",
    )
    save_archive: bool = Field(
        default=True,
        description="Simpan konteks arsip ke storage lokal bila transcript/summary disertakan.",
    )


class AdaptivePregenerateResponse(BaseModel):
    """Respons hasil generate / pre-warm cache materi adaptif."""

    lecture_id: str
    hadir: Optional[AdaptiveMaterialOut] = None
    absen: Optional[AdaptiveMaterialOut] = None


class ArchiveCacheStatusItem(BaseModel):
    """Status kesiapan cache satu arsip kuliah (berguna untuk pengecekan sebelum pameran)."""

    lecture_id: str
    course_name: str = ""
    lecture_title: str = ""
    hadir_cached: bool = False
    absen_cached: bool = False


class ArchiveListResponse(BaseModel):
    """Daftar arsip lokal beserta status kesiapan cache materi adaptifnya."""

    total: int
    archives: List[ArchiveCacheStatusItem] = Field(default_factory=list)
