import logging
from typing import List, Dict, Any
from fastapi import APIRouter, HTTPException, Depends

from app.database import supabase
from app.services.auth_sso import get_current_user

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/api/v1/meetings", tags=["Lecture Meetings"])


@router.get("/schedule/{id_jadwal}")
async def get_meetings_by_schedule(
    id_jadwal: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Mengambil seluruh daftar sesi pertemuan_kuliah berdasarkan id_jadwal,
    diurutkan dari pertemuan ke-1 hingga terkini, beserta status arsip transkrip AI jika ada.
    """
    user_id = current_user.get("sub")
    logger.info(f"[Meetings API] Fetching meetings for id_jadwal: {id_jadwal} | user_id: {user_id}")

    try:
        res = (
            supabase.table("pertemuan_kuliah")
            .select("""
                *,
                lecture_archives (
                    id,
                    metadata
                )
            """)
            .eq("id_jadwal", id_jadwal)
            .order("pertemuan_ke", desc=False)
            .execute()
        )

        data = res.data or []

        formatted_meetings: List[Dict[str, Any]] = []
        for item in data:
            archives = item.get("lecture_archives") or []
            archive_info = None

            if isinstance(archives, list) and len(archives) > 0:
                archive_info = archives[0]
            elif isinstance(archives, dict):
                archive_info = archives

            metadata = archive_info.get("metadata", {}) if archive_info else {}

            formatted_meetings.append({
                "id_pertemuan": item.get("id_pertemuan") or item.get("id"),
                "id_jadwal": item.get("id_jadwal"),
                "pertemuan_ke": item.get("pertemuan_ke"),
                "tanggal_pertemuan": item.get("tanggal_pertemuan"),
                "topik": item.get("topik"),
                "status": item.get("status", "Terjadwal"),
                "id_arsip": archive_info.get("id") if archive_info else None,
                "status_pemrosesan": metadata.get("status_pemrosesan", "none" if not archive_info else "completed")
            })

        return formatted_meetings

    except Exception as err:
        logger.error(f"[Meetings API] Error fetching meetings for schedule {id_jadwal}: {str(err)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Gagal mengambil daftar pertemuan perkuliahan: {str(err)}"
        )