from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from pydantic import BaseModel
from app.services.auth_sso import get_current_user
from supabase import create_client
from app.config import settings
import logging

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/api/v1/courses", tags=["Courses"])

supabase = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)

class CourseItem(BaseModel):
    jadwal_id: str
    kode_matkul: str
    nama_matkul: str
    sks: int
    hari: Optional[str] = "-"
    jam: Optional[str] = "-"
    ruang: Optional[str] = "-"
    dosen_nama: Optional[str] = None
    tahun_ajaran: Optional[str] = "-"

@router.get("/my-courses", response_model=List[CourseItem])
async def get_my_courses(
    tahun_ajaran: Optional[str] = Query(default=None, description="Filter semester akademik (Bypassed)"),
    current_user: dict = Depends(get_current_user)
):
    """
    Mengambil seluruh mata kuliah aktif mahasiswa/dosen tanpa memfilter tahun_ajaran.
    """
    user_id = current_user.get("sub")
    role = str(current_user.get("role", "mahasiswa")).lower()

    logger.info(f"[Courses API] Fetching ALL courses for user_id: {user_id} | role: {role}")

    try:
        courses_list = []

        # =====================================================================
        # 1. ALUR DOSEN
        # =====================================================================
        if role == "dosen":
            res = supabase.table("jadwal_kuliah") \
                .select("""
                    id_jadwal, 
                    hari, 
                    jam_mulai, 
                    semester_akademik, 
                    mata_kuliah (kode_matkul, nama_matkul, sks),
                    ruangan!id_ruangan (nama_ruangan)
                """) \
                .eq("id_dosen", user_id) \
                .execute()

            for item in res.data:
                matkul = item.get("mata_kuliah") or {}
                ruangan = item.get("ruangan") or {}
                courses_list.append(CourseItem(
                    jadwal_id=str(item["id_jadwal"]),
                    kode_matkul=matkul.get("kode_matkul", "-"),
                    nama_matkul=matkul.get("nama_matkul", "Tanpa Nama"),
                    sks=matkul.get("sks", 0),
                    hari=item.get("hari"),
                    jam=item.get("jam_mulai"),
                    ruang=ruangan.get("nama_ruangan", "-"),
                    tahun_ajaran=str(item.get("semester_akademik", "-"))
                ))

        # =====================================================================
        # 2. ALUR MAHASISWA
        # =====================================================================
        else:
            # Step A: Ambil semua id_jadwal milik mahasiswa dari peserta_kelas
            peserta_res = supabase.table("peserta_kelas") \
                .select("id_jadwal") \
                .eq("id_mahasiswa", user_id) \
                .execute()

            logger.info(f"[Courses API] Peserta kelas rows: {len(peserta_res.data)}")

            if not peserta_res.data:
                return []

            jadwal_ids = [row["id_jadwal"] for row in peserta_res.data if row.get("id_jadwal")]

            # Step B: Query detail jadwal_kuliah tanpa filter semester_akademik
            jadwal_res = supabase.table("jadwal_kuliah") \
                .select("""
                    id_jadwal,
                    hari,
                    jam_mulai,
                    semester_akademik,
                    mata_kuliah (kode_matkul, nama_matkul, sks),
                    dosen!id_dosen (nama_dosen),
                    ruangan!id_ruangan (nama_ruangan)
                """) \
                .in_("id_jadwal", jadwal_ids) \
                .execute()

            logger.info(f"[Courses API] Jadwal details rows: {len(jadwal_res.data)}")

            for jadwal in jadwal_res.data:
                matkul = jadwal.get("mata_kuliah") or {}
                dosen = jadwal.get("dosen") or {}
                ruangan = jadwal.get("ruangan") or {}

                courses_list.append(CourseItem(
                    jadwal_id=str(jadwal.get("id_jadwal", "")),
                    kode_matkul=matkul.get("kode_matkul", "-"),
                    nama_matkul=matkul.get("nama_matkul", "Tanpa Nama"),
                    sks=matkul.get("sks", 0),
                    hari=jadwal.get("hari"),
                    jam=jadwal.get("jam_mulai"),
                    ruang=ruangan.get("nama_ruangan", "-"),
                    dosen_nama=dosen.get("nama_dosen", "Dosen Pengampu"),
                    tahun_ajaran=str(jadwal.get("semester_akademik", "-"))
                ))

        logger.info(f"[Courses API] Returning {len(courses_list)} items")
        return courses_list

    except Exception as e:
        logger.error(f"[Courses API] Error fetching courses: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Gagal mengambil data mata kuliah: {str(e)}"
        )