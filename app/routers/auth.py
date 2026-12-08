# app/routers/auth.py
import uuid
import logging
from typing import Optional
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel

from app.config import settings
from app.database import supabase
from app.services.auth_sso import (
    jit_provisioning_user, 
    create_local_jwt_session,
    get_current_user
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication Gateway"])
logger = logging.getLogger("uvicorn.error")

SUPERAPP_DASHBOARD_URL = "https://mysuka.web.id/archive/dashboard"


class MockLoginRequest(BaseModel):
    identifier: str = "2310605001"
    role: str = "mahasiswa"
    name: str = "Aisyah Ayudia Inara"
    email: str = "2310605001@student.uin-suka.ac.id"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    mysuka_user_id: str
    user_name: str
    auth_source: str
    dashboard_redirect: str


@router.post("/sso/mock-login", response_model=TokenResponse)
async def sso_mock_login(payload: MockLoginRequest):
    """
    [DEV ONLY] Bypass login My-SUKA untuk testing lokal.
    Otomatis ditolak pada lingkungan Production.
    """
    is_production = getattr(settings, "ENV", "production").lower() == "production"
    if is_production:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Mock login ditutup pada lingkungan produksi."
        )

    try:
        mock_sub = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"mock-{payload.identifier}"))
        
        user_info = {
            "sub": mock_sub,
            "identifier": payload.identifier,
            "role": payload.role,
            "name": payload.name,
            "email": payload.email
        }

        internal_user_id, display_nama = jit_provisioning_user(user_info)
        
        access_token = create_local_jwt_session(
            user_id=internal_user_id, 
            role=payload.role,
            mysuka_user_id=mock_sub,
            name=display_nama,
            auth_source="mock_dev"
        )

        return TokenResponse(
            access_token=access_token,
            role=payload.role,
            mysuka_user_id=internal_user_id,
            user_name=display_nama,
            auth_source="mock_dev",
            dashboard_redirect=SUPERAPP_DASHBOARD_URL
        )

    except Exception as err:
        logger.error(f"Error in sso_mock_login: {err}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Mock login error: {str(err)}"
        )


@router.get("/me")
async def get_current_user_profile(current_user: dict = Depends(get_current_user)):
    """
    Endpoint verifikasi status token sesi lokal yang sedang aktif.
    """
    return {
        "user_id": current_user.get("sub"),
        "role": current_user.get("role"),
        "auth_source": current_user.get("auth_source"),
        "name": current_user.get("name") or current_user.get("nama"),
        "mysuka_user_id": current_user.get("mysuka_user_id"),
        "sid": current_user.get("sid")
    }


@router.get("/debug-sso-insert")
async def debug_sso_insert():
    """[DEV ONLY] Endpoint tes koneksi & write Supabase."""
    is_production = getattr(settings, "ENV", "production").lower() == "production"
    if is_production:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Debug route ditutup pada lingkungan produksi."
        )

    test_sub = str(uuid.uuid4())
    try:
        res = supabase.table("sso_users").upsert({
            "mysuka_sub": test_sub,
            "identifier": "2310605001",
            "role": "mahasiswa",
            "email": "2310605001@student.uin-suka.ac.id",
            "nama": "Aisyah Ayudia Inara",
            "last_login": datetime.now(timezone.utc).isoformat()
        }, on_conflict="mysuka_sub").execute()
        
        return {
            "status": "SUCCESS",
            "inserted_data": res.data,
            "supabase_url": getattr(settings, "SUPABASE_URL", "")
        }
    except Exception as e:
        return {
            "status": "ERROR",
            "error_detail": str(e),
            "supabase_url": getattr(settings, "SUPABASE_URL", "")
        }