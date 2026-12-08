import logging
from typing import List, Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import supabase
from app.services.auth_sso import get_current_user

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/api/v1/courses", tags=["Courses"])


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


def semester_mismatch(target: str, actual: str) -> bool:
    """Mengabaikan perbedaan simbol seperti '-' vs '/' atau spasi."""
    if not target or not actual:
        return False
    t_clean = target.replace("-", "").replace("/", "").strip().lower()
    a_clean = actual.replace("-", "").replace("/", "").strip().lower()
    return (t_clean not in a_clean) and (a_clean not in t_clean)


@router.get("/my-courses", response_model=List[CourseItem])
async def get_my_courses(
    tahun_ajaran: Optional[str] = Query(default=None, description="Filter semester akademik"),
    current_user: dict = Depends(get_current_user)
):
    """
    Mengambil daftar mata kuliah yang diikuti oleh Mahasiswa atau diampu oleh Dosen.
    Mendukung filter semester akademik yang fleksibel.
    """
    user_id = current_user.get("sub")
    mysuka_user_id = current_user.get("mysuka_user_id")
    role = str(current_user.get("role", "mahasiswa")).lower()

    logger.info(f"[Courses API] Fetching for user_id: {user_id} (mysuka: {mysuka_user_id}) | role: {role} | filter: {tahun_ajaran}")

    try:
        courses_list: List[CourseItem] = []

        if role == "dosen":
            res = supabase.table("jadwal_kuliah") \
                .select("""
                    id_jadwal, hari, jam_mulai, semester_akademik,
                    mata_kuliah (kode_matkul, nama_matkul, sks),
                    ruangan (nama_ruangan)
                """) \
                .eq("id_dosen", user_id) \
                .execute()

            raw_data = res.data or []

            if not raw_data and mysuka_user_id:
                res_fallback = supabase.table("jadwal_kuliah") \
                    .select("""
                        id_jadwal, hari, jam_mulai, semester_akademik,
                        mata_kuliah (kode_matkul, nama_matkul, sks),
                        ruangan (nama_ruangan)
                    """) \
                    .eq("id_dosen", mysuka_user_id) \
                    .execute()
                raw_data = res_fallback.data or []

            for item in raw_data:
                sem_db = str(item.get("semester_akademik") or "")
                if tahun_ajaran and tahun_ajaran.strip() and semester_mismatch(tahun_ajaran, sem_db):
                    continue

                matkul = item.get("mata_kuliah") or {}
                ruangan = item.get("ruangan") or {}
                
                if isinstance(matkul, list) and len(matkul) > 0:
                    matkul = matkul[0]
                if isinstance(ruangan, list) and len(ruangan) > 0:
                    ruangan = ruangan[0]

                courses_list.append(CourseItem(
                    jadwal_id=str(item.get("id_jadwal") or item.get("id") or ""),
                    kode_matkul=matkul.get("kode_matkul", "-"),
                    nama_matkul=matkul.get("nama_matkul", "Tanpa Nama"),
                    sks=matkul.get("sks", 0),
                    hari=item.get("hari") or "-",
                    jam=item.get("jam_mulai") or "-",
                    ruang=ruangan.get("nama_ruangan", "-"),
                    dosen_nama=current_user.get("name") or "Dosen Pengampu",
                    tahun_ajaran=sem_db
                ))

        else:
            res = supabase.table("peserta_kelas") \
                .select("""
                    id_jadwal,
                    jadwal_kuliah!inner (
                        id_jadwal, hari, jam_mulai, semester_akademik,
                        mata_kuliah (kode_matkul, nama_matkul, sks),
                        dosen (nama_dosen),
                        ruangan (nama_ruangan)
                    )
                """) \
                .eq("id_mahasiswa", user_id) \
                .execute()

            raw_data = res.data or []

            if not raw_data and mysuka_user_id:
                res_fallback = supabase.table("peserta_kelas") \
                    .select("""
                        id_jadwal,
                        jadwal_kuliah!inner (
                            id_jadwal, hari, jam_mulai, semester_akademik,
                            mata_kuliah (kode_matkul, nama_matkul, sks),
                            dosen (nama_dosen),
                            ruangan (nama_ruangan)
                        )
                    """) \
                    .eq("id_mahasiswa", mysuka_user_id) \
                    .execute()
                raw_data = res_fallback.data or []

            logger.info(f"[Courses API] Mahasiswa rows retrieved: {len(raw_data)}")

            for row in raw_data:
                jadwal = row.get("jadwal_kuliah") or {}
                if not jadwal:
                    continue

                sem_db = str(jadwal.get("semester_akademik") or "")

                if tahun_ajaran and tahun_ajaran.strip() and semester_mismatch(tahun_ajaran, sem_db):
                    continue

                matkul = jadwal.get("mata_kuliah") or {}
                dosen = jadwal.get("dosen") or {}
                ruangan = jadwal.get("ruangan") or {}

                if isinstance(matkul, list) and len(matkul) > 0:
                    matkul = matkul[0]
                if isinstance(dosen, list) and len(dosen) > 0:
                    dosen = dosen[0]
                if isinstance(ruangan, list) and len(ruangan) > 0:
                    ruangan = ruangan[0]

                courses_list.append(CourseItem(
                    jadwal_id=str(jadwal.get("id_jadwal") or row.get("id_jadwal") or ""),
                    kode_matkul=matkul.get("kode_matkul", "-"),
                    nama_matkul=matkul.get("nama_matkul", "Tanpa Nama"),
                    sks=matkul.get("sks", 0),
                    hari=jadwal.get("hari") or "-",
                    jam=jadwal.get("jam_mulai") or "-",
                    ruang=ruangan.get("nama_ruangan", "-"),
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