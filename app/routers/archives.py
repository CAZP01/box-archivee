import os
import shutil
import tempfile
import logging
import asyncio
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks, Depends
from app.database import supabase
from app.services.auth_sso import get_current_user
from app.services.ai_pipeline import transcribe_audio_groq, generate_ai_summary

logger = logging.getLogger("uvicorn.error")
router = APIRouter(prefix="/api/v1/archives", tags=["Lecture Archives"])


async def run_ai_pipeline_task(
    archive_id: str,
    id_pertemuan: str,
    temp_file_path: str,
    course_name: str,
    pertemuan_ke: int,
    topik: str
):
    try:
        transkrip_raw, transkrip_timestamped = await transcribe_audio_groq(temp_file_path)
        ringkasan_ai = await generate_ai_summary(transkrip_raw, topik)
        
        final_course_name = ringkasan_ai.get("course_name") or course_name or "Mata Kuliah Umum"
        durasi_detik = int(transkrip_timestamped[-1]["end"]) if transkrip_timestamped else 0

        supabase.table("lecture_archives").update({
            "course_name": final_course_name,
            "transkrip": transkrip_raw,
            "segmen_transkrip": transkrip_timestamped,
            "ringkasan": ringkasan_ai,
            "metadata": {
                "pertemuan_ke": pertemuan_ke,
                "topik": topik,
                "durasi_detik": durasi_detik,
                "status_pemrosesan": "completed"
            }
        }).eq("id", archive_id).execute()

        supabase.table("pertemuan_kuliah").update({
            "status": "Selesai"
        }).eq("id_pertemuan", id_pertemuan).execute()

        logger.info(f"[TASK] Selesai! Course: '{final_course_name}' untuk meeting_id: {id_pertemuan}")

    except Exception as err:
        logger.error(f"[TASK] Gagal memproses archive_id {archive_id}: {err}")
        
        try:
            supabase.table("lecture_archives").update({
                "metadata": {
                    "pertemuan_ke": pertemuan_ke,
                    "topik": topik,
                    "status_pemrosesan": "failed",
                    "error_log": str(err)
                }
            }).eq("id", archive_id).execute()

            supabase.table("pertemuan_kuliah").update({
                "status": "Gagal"
            }).eq("id_pertemuan", id_pertemuan).execute()
        except Exception as db_err:
            logger.error(f"[TASK] Gagal update status error ke DB: {db_err}")

    finally:
        if os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
            except Exception:
                pass


@router.post("/process-ephemeral")
async def process_lecture_audio(
    background_tasks: BackgroundTasks,
    id_jadwal: str = Form(..., description="UUID jadwal kuliah dari dashboard"),
    topik: str = Form(..., description="Topik materi perkuliahan hari ini"),
    file: UploadFile = File(...),
    course_name: Optional[str] = Form("Mata Kuliah", description="Nama mata kuliah (opsional)"),
    current_user: dict = Depends(get_current_user)
):
    existing_meetings = (
        supabase.table("pertemuan_kuliah")
        .select("pertemuan_ke")
        .eq("id_jadwal", id_jadwal)
        .order("pertemuan_ke", desc=True)
        .limit(1)
        .execute()
    )

    if existing_meetings.data:
        pertemuan_ke = existing_meetings.data[0]["pertemuan_ke"] + 1
    else:
        pertemuan_ke = 1

    now_iso = datetime.now(timezone.utc).isoformat()
    
    pertemuan_res = supabase.table("pertemuan_kuliah").insert({
        "id_jadwal": id_jadwal,
        "pertemuan_ke": pertemuan_ke,
        "tanggal_pertemuan": now_iso,
        "topik": topik,
        "status": "Terjadwal"
    }).execute()

    if not pertemuan_res.data:
        raise HTTPException(status_code=500, detail="Gagal membuat sesi pertemuan_kuliah baru di database.")

    new_meeting = pertemuan_res.data[0]
    id_pertemuan = new_meeting.get("id_pertemuan") or new_meeting.get("id")

    ext = os.path.splitext(file.filename)[1].lower() if file.filename else ".mp3"
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as temp_file:
        shutil.copyfileobj(file.file, temp_file)
        temp_file_path = temp_file.name

    db_res = supabase.table("lecture_archives").insert({
        "lecture_id": id_pertemuan,
        "course_name": course_name,
        "transkrip": "",
        "segmen_transkrip": [],
        "ringkasan": {},
        "metadata": {
            "pertemuan_ke": pertemuan_ke,
            "topik": topik,
            "status_pemrosesan": "pending"
        }
    }).execute()

    if not db_res.data:
        raise HTTPException(status_code=500, detail="Gagal mencatat arsip ke database.")

    archive_id = db_res.data[0]["id"]

    background_tasks.add_task(
        run_ai_pipeline_task,
        archive_id=archive_id,
        id_pertemuan=id_pertemuan,
        temp_file_path=temp_file_path,
        course_name=course_name,
        pertemuan_ke=pertemuan_ke,
        topik=topik
    )

    return {
        "id_arsip": archive_id,
        "id_pertemuan": id_pertemuan,
        "pertemuan_ke": pertemuan_ke,
        "status": "processing",
        "message": f"Sesi Pertemuan Ke-{pertemuan_ke} berhasil dibuat dan audio sedang diproses oleh AI."
    }


@router.get("/status/{archive_id}")
async def get_archive_status(
    archive_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Endpoint ringan untuk polling dari FE guna mengecek status pemrosesan AI.
    """
    res = (
        supabase.table("lecture_archives")
        .select("metadata")
        .eq("id", archive_id)
        .execute()
    )

    if not res.data:
        raise HTTPException(
            status_code=404,
            detail=f"Arsip dengan ID '{archive_id}' tidak ditemukan."
        )

    metadata = res.data[0].get("metadata", {})
    return {
        "id_arsip": archive_id,
        "status_pemrosesan": metadata.get("status_pemrosesan", "unknown"),
        "topik": metadata.get("topik", ""),
        "pertemuan_ke": metadata.get("pertemuan_ke", None),
        "durasi_detik": metadata.get("durasi_detik", 0),
        "error_log": metadata.get("error_log", None)
    }

@router.get("/meeting/{id_pertemuan}")
async def get_archive_by_meeting(
    id_pertemuan: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Mengambil arsip perkuliahan berdasarkan UUID id_pertemuan dari tabel pertemuan_kuliah.
    """
    res = (
        supabase.table("lecture_archives")
        .select("*")
        .eq("lecture_id", id_pertemuan)
        .execute()
    )

    if not res.data:
        raise HTTPException(
            status_code=404,
            detail=f"Belum ada arsip perkuliahan untuk sesi pertemuan '{id_pertemuan}'."
        )

    return res.data[0]


@router.get("/{archive_id}")
async def get_archive_detail(
    archive_id: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Mengambil detail lengkap arsip perkuliahan (transkrip, segmen, ringkasan AI).
    """
    res = (
        supabase.table("lecture_archives")
        .select("*")
        .eq("id", archive_id)
        .execute()
    )

    if not res.data:
        raise HTTPException(
            status_code=404,
            detail=f"Arsip dengan ID '{archive_id}' tidak ditemukan."
        )

    return res.data[0]