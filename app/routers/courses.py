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
    tahun_ajaran: str = Query(default="2026-2027", description="Filter tahun ajaran, misal: 2026-2027 atau 2025-2026"),
    current_user: dict = Depends(get_current_user)
):
    """
    Mengambil mata kuliah sesuai role pengguna (Dosen/Mahasiswa) dan tahun ajaran aktif.
    """
    user_id = current_user.get("sub")
    role = current_user.get("role")

    try:
        courses_list = []

        # ---------------------------------------------------------------------
        # ALUR DOSEN: Query jadwal_kuliah tempat dosen mengampu pada tahun_ajaran tsb
        # ---------------------------------------------------------------------
        if role.lower() == "dosen":
            res = supabase.table("jadwal_kuliah") \
                .select("id, hari, jam, ruang, tahun_ajaran, matkul(kode_matkul, nama_matkul, sks)") \
                .eq("dosen_id", user_id) \
                .eq("tahun_ajaran", tahun_ajaran) \
                .execute()

            for item in res.data:
                matkul = item.get("matkul") or {}
                courses_list.append(CourseItem(
                    jadwal_id=str(item["id"]),
                    kode_matkul=matkul.get("kode_matkul", "-"),
                    nama_matkul=matkul.get("nama_matkul", "Tanpa Nama"),
                    sks=matkul.get("sks", 0),
                    hari=item.get("hari"),
                    jam=item.get("jam"),
                    ruang=item.get("ruang"),
                    tahun_ajaran=item.get("tahun_ajaran")
                ))

        # ---------------------------------------------------------------------
        # ALUR MAHASISWA: Query peserta_kelas join jadwal_kuliah bertahun_ajaran tsb
        # ---------------------------------------------------------------------
        else:
            res = supabase.table("peserta_kelas") \
                .select("""
                    jadwal_kuliah!inner (
                        id,
                        hari,
                        jam,
                        ruang,
                        tahun_ajaran,
                        matkul (kode_matkul, nama_matkul, sks),
                        dosen (nama)
                    )
                """) \
                .eq("mahasiswa_id", user_id) \
                .eq("jadwal_kuliah.tahun_ajaran", tahun_ajaran) \
                .execute()

            for row in res.data:
                jadwal = row.get("jadwal_kuliah") or {}
                matkul = jadwal.get("matkul") or {}
                dosen = jadwal.get("dosen") or {}

                courses_list.append(CourseItem(
                    jadwal_id=str(jadwal.get("id", "")),
                    kode_matkul=matkul.get("kode_matkul", "-"),
                    nama_matkul=matkul.get("nama_matkul", "Tanpa Nama"),
                    sks=matkul.get("sks", 0),
                    hari=jadwal.get("hari"),
                    jam=jadwal.get("jam"),
                    ruang=jadwal.get("ruang"),
                    dosen_nama=dosen.get("nama", "Dosen Pengampu"),
                    tahun_ajaran=jadwal.get("tahun_ajaran")
                ))

        return courses_list

    except Exception as e:
        raise HTTPException(
            status_code=500, 
            detail=f"Gagal memfilter data mata kuliah: {str(e)}"
        )