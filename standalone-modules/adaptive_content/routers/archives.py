"""
Endpoint REST API Arsip & Adaptive Content Distribution (FR-06 – FR-08):
- GET    /api/v1/archives/adaptive-content                  : Ambil materi adaptif (Hadir/Absen) + cache & fallback
- POST   /api/v1/archives/register                          : Daftarkan arsip perkuliahan (opsional langsung pre-generate)
- POST   /api/v1/archives/adaptive-content/generate         : Pre-generate / refresh cache (Hadir & Absen)
- GET    /api/v1/archives/list                              : Cek daftar arsip & kesiapan cache pameran
- DELETE /api/v1/archives/adaptive-content/cache/{lecture_id}: Hapus cache materi adaptif pertemuan tertentu
"""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

try:
    from schema.archive import (
        AdaptiveGenerateRequest,
        AdaptiveMaterialOut,
        AdaptivePregenerateResponse,
        ArchiveCacheStatusItem,
        ArchiveListResponse,
        RegisterArchiveRequest,
        RegisterArchiveResponse,
    )
    from services.adaptive_content_agent import (
        ArchiveContext,
        ArchiveSummarySegments,
        adaptive_agent,
    )
except ImportError:
    try:
        from app.schema.archive import (
            AdaptiveGenerateRequest,
            AdaptiveMaterialOut,
            AdaptivePregenerateResponse,
            ArchiveCacheStatusItem,
            ArchiveListResponse,
            RegisterArchiveRequest,
            RegisterArchiveResponse,
        )
    except ImportError:
        from app.schemas.archive import (
            AdaptiveGenerateRequest,
            AdaptiveMaterialOut,
            AdaptivePregenerateResponse,
            ArchiveCacheStatusItem,
            ArchiveListResponse,
            RegisterArchiveRequest,
            RegisterArchiveResponse,
        )
    from app.services.adaptive_content_agent import (
        ArchiveContext,
        ArchiveSummarySegments,
        adaptive_agent,
    )

router = APIRouter(prefix="/api/v1/archives", tags=["Archives & Adaptive Distribution"])


def _to_material_out(result) -> AdaptiveMaterialOut:
    return AdaptiveMaterialOut.model_validate(result.model_dump(mode="json"))


@router.get("/adaptive-content", response_model=AdaptiveMaterialOut)
async def get_adaptive_content(
    lecture_id: str = Query(..., min_length=1, description="ID sesi perkuliahan."),
    is_present: bool = Query(..., description="Status kehadiran mahasiswa (True=Hadir, False=Absen)."),
    refresh: bool = Query(
        default=False,
        description="Jika True, abaikan cache disk dan minta generasi ulang dari Gemini.",
    ),
):
    """
    Menyuapkan distribusi materi adaptif berbasis data presensi (FR-06 – FR-08):
    - Mahasiswa Hadir (`is_present=True`): Rekomendasi pengayaan materi lanjutan.
    - Mahasiswa Absen (`is_present=False`): Materi pendukung dasar penutup ketertinggalan.

    Mendukung persistent disk cache (0 token saat cache hit), multi-key Gemini rotation,
    dan smart local fallback ketika API/internet tidak tersedia.
    """
    try:
        result = await adaptive_agent.get_adaptive_content(
            lecture_id=lecture_id,
            is_present=is_present,
            force_refresh=refresh,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Gagal menyusun materi adaptif: {exc}",
        ) from exc

    return _to_material_out(result)


@router.post("/register", response_model=RegisterArchiveResponse)
async def register_archive(payload: RegisterArchiveRequest):
    """
    Simpan arsip perkuliahan (transkrip + ringkasan 3 segmen hasil Proses 3.0)
    agar siap digunakan oleh Adaptive Content Agent.
    """
    try:
        archive = adaptive_agent.archive_repo.save_archive(
            lecture_id=payload.lecture_id,
            transcript=payload.transcript,
            summary=payload.summary.model_dump(mode="json"),
            course_name=payload.course_name,
            lecture_title=payload.lecture_title,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Gagal menyimpan arsip perkuliahan: {exc}",
        ) from exc

    hadir_source: Optional[str] = None
    absen_source: Optional[str] = None
    if payload.pregenerate:
        generated = await adaptive_agent.pregenerate_lecture(
            archive.lecture_id,
            archive_override=archive,
            force_refresh=True,
        )
        hadir_source = generated["hadir"].source
        absen_source = generated["absen"].source

    return RegisterArchiveResponse(
        status="success",
        lecture_id=archive.lecture_id,
        content_fingerprint=archive.content_fingerprint(),
        pregenerated=payload.pregenerate,
        hadir_source=hadir_source,
        absen_source=absen_source,
    )


@router.post("/adaptive-content/generate", response_model=AdaptivePregenerateResponse)
async def generate_adaptive_content(payload: AdaptiveGenerateRequest):
    """
    Generate atau pre-warm cache materi adaptif untuk satu pertemuan.
    Cocok dijalankan sebelum pameran kampus agar akses pengunjung tidak memakai kuota token.
    """
    archive_override: Optional[ArchiveContext] = None
    has_inline_content = bool(
        (payload.transcript and payload.transcript.strip())
        or (
            payload.summary
            and (
                payload.summary.poin_utama_materi
                or payload.summary.sesi_tanya_jawab
                or payload.summary.tugas
            )
        )
    )

    if has_inline_content:
        summary_segments = (
            ArchiveSummarySegments.model_validate(payload.summary.model_dump(mode="json"))
            if payload.summary is not None
            else ArchiveSummarySegments()
        )
        if payload.save_archive:
            try:
                archive_override = adaptive_agent.archive_repo.save_archive(
                    lecture_id=payload.lecture_id,
                    transcript=payload.transcript or "",
                    summary=summary_segments,
                    course_name=payload.course_name or "",
                    lecture_title=payload.lecture_title or "",
                )
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        else:
            archive_override = ArchiveContext(
                lecture_id=payload.lecture_id,
                course_name=payload.course_name or "",
                lecture_title=payload.lecture_title or "",
                transcript=payload.transcript or "",
                summary=summary_segments,
                source_origin="inline_request",
            )

    try:
        if payload.is_present is None:
            pair = await adaptive_agent.pregenerate_lecture(
                payload.lecture_id,
                archive_override=archive_override,
                force_refresh=payload.force_refresh,
            )
            return AdaptivePregenerateResponse(
                lecture_id=payload.lecture_id,
                hadir=_to_material_out(pair["hadir"]),
                absen=_to_material_out(pair["absen"]),
            )

        single = await adaptive_agent.get_adaptive_content(
            payload.lecture_id,
            is_present=payload.is_present,
            archive_override=archive_override,
            force_refresh=payload.force_refresh,
        )
        return AdaptivePregenerateResponse(
            lecture_id=payload.lecture_id,
            hadir=_to_material_out(single) if payload.is_present else None,
            absen=_to_material_out(single) if not payload.is_present else None,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Gagal men-generate materi adaptif: {exc}",
        ) from exc


@router.get("/list", response_model=ArchiveListResponse)
async def list_archives_and_cache_status():
    """Tampilkan daftar arsip lokal beserta status kesiapan cache (Hadir & Absen)."""
    archives = adaptive_agent.archive_repo.list_local_archives()
    items = [
        ArchiveCacheStatusItem(
            lecture_id=arc.lecture_id,
            course_name=arc.course_name,
            lecture_title=arc.lecture_title,
            hadir_cached=adaptive_agent.cache_store.has_cache(arc.lecture_id, True),
            absen_cached=adaptive_agent.cache_store.has_cache(arc.lecture_id, False),
        )
        for arc in archives
    ]
    return ArchiveListResponse(total=len(items), archives=items)


@router.delete("/adaptive-content/cache/{lecture_id}")
async def clear_adaptive_content_cache(
    lecture_id: str,
    is_present: Optional[bool] = Query(
        default=None,
        description="Kosongkan untuk menghapus cache Hadir & Absen sekaligus.",
    ),
):
    """Hapus cache disk materi adaptif untuk sesi perkuliahan tertentu."""
    removed = adaptive_agent.cache_store.clear(lecture_id, is_present=is_present)
    return {
        "status": "cleared",
        "lecture_id": lecture_id,
        "removed_files": removed,
    }
