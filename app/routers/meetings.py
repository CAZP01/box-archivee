from fastapi import APIRouter, HTTPException, Depends
from app.database import supabase
from app.services.auth_sso import get_current_user

router = APIRouter(prefix="/api/v1/meetings", tags=["Lecture Meetings"])

@router.get("/schedule/{id_jadwal}")
async def get_meetings_by_schedule(
    id_jadwal: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Mengambil seluruh daftar sesi pertemuan_kuliah berdasarkan id_jadwal,
    diurutkan dari pertemuan ke-1 hingga terkini.
    """
    try:
        res = (
            supabase.table("pertemuan_kuliah")
            .select("*")
            .eq("id_jadwal", id_jadwal)
            .order("pertemuan_ke", desc=False)
            .execute()
        )

        return res.data

    except Exception as err:
        raise HTTPException(
            status_code=500,
            detail=f"Gagal mengambil daftar pertemuan: {str(err)}"
        )