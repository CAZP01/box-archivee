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
    tahun_ajaran: Optional[str] = "2026-2027"

@router.get("/my-courses", response_model=List[CourseItem])
async def get_my_courses(
    tahun_ajaran: Optional[str] = Query(default=None, description="Filter semester akademik"),
    current_user: dict = Depends(get_current_user)
):
    """
    Mengambil mata kuliah aktif mahasiswa/dosen.
    """
    user_id = current_user.get("sub")
    role = str(current_user.get("role", "mahasiswa")).lower()

    logger.info(f"[Courses API] Fetching for user_id: {user_id} | role: {role} | filter: {tahun_ajaran}")

    try:
        courses_list = []

        # =====================================================================
        # 1. ALUR DOSEN
        # =====================================================================
        if role == "dosen":
            query = supabase.table("jadwal_kuliah") \
                .select("id_jadwal, hari, jam_mulai, ruang, semester_akademik, mata_kuliah(kode_matkul, nama_matkul, sks)") \
                .eq("id_dosen", user_id)

            if tahun_ajaran:
                query = query.eq("semester_akademik", tahun_ajaran)

            res = query.execute()
            logger.info(f"[Courses API] Dosen raw rows found: {len(res.data)}")

            for item in res.data:
                matkul = item.get("mata_kuliah") or {}
                courses_list.append(CourseItem(
                    jadwal_id=str(item["id_jadwal"]),
                    kode_matkul=matkul.get("kode_matkul", "-"),
                    nama_matkul=matkul.get("nama_matkul", "Tanpa Nama"),
                    sks=matkul.get("sks", 0),
                    hari=item.get("hari"),
                    jam=item.get("jam_mulai"),
                    ruang=item.get("ruang"),
                    tahun_ajaran=item.get("semester_akademik")
                ))

        # =====================================================================
        # 2. ALUR MAHASISWA
        # =====================================================================
        else:
            # Query peserta_kelas berdasarkan id_mahasiswa
            res = supabase.table("peserta_kelas") \
                .select("""
                    id_jadwal,
                    jadwal_kuliah!inner (
                        id_jadwal,
                        hari,
                        jam_mulai,
                        ruang,
                        semester_akademik,
                        mata_kuliah (kode_matkul, nama_matkul, sks),
                        dosen!id_dosen (nama_dosen)
                    )
                """) \
                .eq("id_mahasiswa", user_id) \
                .execute()

            logger.info(f"[Courses API] Mahasiswa raw rows found: {len(res.data)}")

            for row in res.data:
                jadwal = row.get("jadwal_kuliah") or {}
                if not jadwal:
                    continue

                sem_db = str(jadwal.get("semester_akademik", ""))

                # Filter tahun_ajaran di level Python jika parameter dikirim
                if tahun_ajaran and semester_mismatch(tahun_ajaran, sem_db):
                    continue

                matkul = jadwal.get("mata_kuliah") or {}
                dosen = jadwal.get("dosen") or {}

                courses_list.append(CourseItem(
                    jadwal_id=str(jadwal.get("id_jadwal", "")),
                    kode_matkul=matkul.get("kode_matkul", "-"),
                    nama_matkul=matkul.get("nama_matkul", "Tanpa Nama"),
                    sks=matkul.get("sks", 0),
                    hari=jadwal.get("hari"),
                    jam=jadwal.get("jam_mulai"),
                    ruang=jadwal.get("ruang"),
                    dosen_nama=dosen.get("nama_dosen", "Dosen Pengampu"),
                    tahun_ajaran=sem_db
                ))

        return courses_list

    except Exception as e:
        logger.error(f"[Courses API] Error fetching courses: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500, 
            detail=f"Gagal memfilter data mata kuliah: {str(e)}"
        )


def semester_mismatch(target: str, actual: str) -> bool:
    """Helper pencocokan toleran untuk variasi penulisan semester (misal: '2026-2027' vs '2026/2027')."""
    if not target or not actual:
        return False
    t_clean = target.replace("-", "").replace("/", "").strip()
    a_clean = actual.replace("-", "").replace("/", "").strip()
    return t_clean not in a_clean and a_clean not in t_clean