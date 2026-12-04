from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from pydantic import BaseModel
from app.services.auth_sso import get_current_user
from supabase import create_client
from app.config import settings

router = APIRouter(prefix="/api/v1/courses", tags=["Courses"])

supabase = create_client(
    settings.SUPABASE_URL, 
    getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", settings.SUPABASE_KEY)
)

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
    tahun_ajaran: str = Query(default="2026-2027", description="Filter semester akademik, misal: 2026-2027 atau 2025-2026"),
    current_user: dict = Depends(get_current_user)
):
    """
    Mengambil mata kuliah sesuai role pengguna (Dosen/Mahasiswa) dan semester akademik aktif.
    """
    user_id = current_user.get("sub")
    role = current_user.get("role")

    try:
        courses_list = []

        # ---------------------------------------------------------------------
        # 1. ALUR DOSEN: Query jadwal_kuliah -> mata_kuliah
        # ---------------------------------------------------------------------
        if role.lower() == "dosen":
            res = supabase.table("jadwal_kuliah") \
                .select("id_jadwal, hari, jam_mulai, ruangan (nama_ruangan), semester_akademik, mata_kuliah(kode_matkul, nama_matkul, sks)") \
                .eq("id_dosen", user_id) \
                .eq("semester_akademik", tahun_ajaran) \
                .execute()

            for item in res.data:
                matkul = item.get("mata_kuliah") or {}
                courses_list.append(CourseItem(
                    jadwal_id=str(item["id_jadwal"]),
                    kode_matkul=matkul.get("kode_matkul", "-"),
                    nama_matkul=matkul.get("nama_matkul", "Tanpa Nama"),
                    sks=matkul.get("sks", 0),
                    hari=item.get("hari"),
                    jam=item.get("jam_mulai"),
                    ruang=item.get("ruangan", {}).get("nama_ruangan", "Tidak Diketahui"),
                    tahun_ajaran=item.get("semester_akademik")
                ))

        # ---------------------------------------------------------------------
        # 2. ALUR MAHASISWA: Query peserta_kelas -> jadwal_kuliah -> mata_kuliah & dosen
        # ---------------------------------------------------------------------
        else:
            res = supabase.table("peserta_kelas") \
                .select("""
                    jadwal_kuliah!inner (
                        id_jadwal,
                        hari,
                        jam_mulai,
                        ruangan (nama_ruangan),
                        semester_akademik,
                        mata_kuliah (kode_matkul, nama_matkul, sks),
                        dosen!id_dosen (nama_dosen)
                    )
                """) \
                .eq("id_mahasiswa", user_id) \
                .eq("jadwal_kuliah.semester_akademik", tahun_ajaran) \
                .execute()

            for row in res.data:
                jadwal = row.get("jadwal_kuliah") or {}
                matkul = jadwal.get("mata_kuliah") or {}
                dosen = jadwal.get("dosen") or {}

                courses_list.append(CourseItem(
                    jadwal_id=str(jadwal.get("id_jadwal", "")),
                    kode_matkul=matkul.get("kode_matkul", "-"),
                    nama_matkul=matkul.get("nama_matkul", "Tanpa Nama"),
                    sks=matkul.get("sks", 0),
                    hari=jadwal.get("hari"),
                    jam=jadwal.get("jam_mulai"),
                    ruang=jadwal.get("ruangan", {}).get("nama_ruangan", "Tidak Diketahui"),
                    dosen_nama=dosen.get("nama_dosen", "Dosen Pengampu"),
                    tahun_ajaran=jadwal.get("semester_akademik")
                ))

        return courses_list

    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Gagal memfilter data mata kuliah: {str(e)}"
        )