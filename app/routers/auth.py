import os
import uuid
import json
import base64
import logging
from typing import Optional, Dict, Any
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Depends, status, Form, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.config import settings
from app.database import supabase
from app.schemas.auth import (
    SSOLaunchResponse, 
    BackChannelLogoutPayload
)
from app.services.auth_sso import (
    sso_config,
    verifier,
    session_index,
    jit_provisioning_user, 
    create_local_jwt_session,
    verify_mysuka_token,
    get_current_user
)
from app.core.mysuka_sso import (
    new_login_transaction,
    exchange_code,
    SsoError,
    Claims
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication Gateway"])

logger = logging.getLogger("uvicorn.error")

SUPERAPP_DASHBOARD_URL = getattr(settings, "MYSUKA_DASHBOARD_URL", "https://mysuka.web.id/archive/dashboard")
PKCE_COOKIE_NAME = "__Secure-archive_sso_tx" if getattr(sso_config, "production", True) else "archive_sso_tx"


class ExchangeCodeRequest(BaseModel):
    code: str
    code_verifier: str
    state: Optional[str] = None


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
    [DEV ONLY] Bypass login My-SUKA dengan mencocokkan NIM/NIP ke DB Supabase.
    Ditolak jika running di lingkungan production.
    """
    is_production = getattr(settings, "ENV", "production").lower() == "production"
    if is_production:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Mock login disabled in production environment."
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


@router.get("/sso/launch", response_model=SSOLaunchResponse)
async def sso_launch(response: Response):
    """
    [PROD] Inisiasi SSO: Membuat state & PKCE S256 challenge, menyimpan transaksi ke Cookie HttpOnly,
    lalu mengembalikan Launch URL My-SUKA.
    """
    if not sso_config:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Konfigurasi SSO My-SUKA belum dikonfigurasi pada environment server."
        )

    try:
        tx = new_login_transaction(sso_config)

        tx_payload = base64.urlsafe_b64encode(
            json.dumps({"state": tx["state"], "verifier": tx["verifier"]}).encode()
        ).decode()

        response.set_cookie(
            key=PKCE_COOKIE_NAME,
            value=tx_payload,
            max_age=300,
            httponly=True,
            secure=getattr(sso_config, "production", True),
            samesite="lax",
            path="/archive"
        )

        return SSOLaunchResponse(launch_url=tx["authorize_url"], state=tx["state"])
    except Exception as err:
        logger.error(f"[SSO Launch] Gagal membuat transaksi SSO: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Gagal menginisiasi SSO launch: {str(err)}"
        )


@router.post("/sso/exchange", response_model=TokenResponse)
async def sso_exchange_code(payload: ExchangeCodeRequest):
    """
    [PROD] Menukar Authorization Code dari My-SUKA SSO (server-to-server) dengan Handoff JWT,
    memvalidasi klaim RS256, melakukan JIT Provisioning, dan menerbitkan Local JWT.
    """
    if not sso_config:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Konfigurasi SSO My-SUKA belum lengkap pada environment server."
        )

    try:
        handoff_jwt = exchange_code(
            sso_config, 
            code=payload.code, 
            code_verifier=payload.code_verifier
        )

        claims: Claims = await verify_mysuka_token(handoff_jwt)

        internal_user_id, display_nama = jit_provisioning_user(claims)
        role = (claims.role or "mahasiswa").lower()

        access_token = create_local_jwt_session(
            user_id=internal_user_id,
            role=role,
            mysuka_user_id=claims.sub,
            name=display_nama,
            auth_source="mysuka",
            sid=claims.sid
        )

        if session_index and claims.sid:
            session_index.bind(
                local_session_id=access_token,
                portal_sid=claims.sid,
                sub=claims.sub,
                auth_source="mysuka"
            )

        return TokenResponse(
            access_token=access_token,
            role=role,
            mysuka_user_id=internal_user_id,
            user_name=display_nama,
            auth_source="mysuka",
            dashboard_redirect=SUPERAPP_DASHBOARD_URL
        )

    except SsoError as sso_err:
        logger.warning(f"[SSO Exchange] SsoError: {sso_err}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Gagal memproses penukaran token SSO: {str(sso_err)}"
        )
    except HTTPException:
        raise
    except Exception as err:
        logger.error(f"[SSO Exchange] Error: {err}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Gagal menukar token My-SUKA: {str(err)}"
        )


@router.post("/sso/backchannel-logout")
async def backchannel_logout(
    request: Request,
    logout_token: Optional[str] = Form(None),
    payload: Optional[BackChannelLogoutPayload] = None
):
    """
    [PROD] Menerima sinyal revocation logout dari Portal Superapp (Kontrak § 9.4).
    Mendukung input berupa Form Data (`logout_token`) maupun JSON Payload.
    """
    token_str = logout_token
    if not token_str and payload:
        token_str = getattr(payload, "logout_token", None) or getattr(payload, "sub", None)
    
    if not token_str:
        try:
            body_json = await request.json()
            token_str = body_json.get("logout_token") or body_json.get("token")
        except Exception:
            pass

    if not token_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Parameter logout_token tidak ditemukan pada request."
        )

    try:
        if verifier:
            claims = verifier.verify_logout(token_str)
            
            def destroy_local_session(session_id: str):
                logger.info(f"[Backchannel Logout] Sesi lokal {session_id} berhasil dicabut.")

            revoked_count = 0
            if claims.sid and session_index:
                revoked_count = session_index.end_by_portal_sid(claims.sid, destroy=destroy_local_session)
            elif claims.sub and session_index:
                revoked_count = session_index.end_by_sub(claims.sub, destroy=destroy_local_session)

            return {
                "status": "success",
                "message": f"Sesi user sub {claims.sub} berhasil direvokasi ({revoked_count} sesi dicabut)."
            }
        else:
            return {"status": "success", "message": "Backchannel logout diproses"}

    except SsoError as err:
        logger.warning(f"[Backchannel Logout] Validasi token gagal: {err}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail=f"Token logout tidak valid: {str(err)}"
        )
    except Exception as err:
        logger.error(f"[Backchannel Logout] Error: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail=str(err)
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
    """[DEV ONLY] Endpoint sementara untuk tes koneksi & penulisan ke sso_users."""
    is_production = getattr(settings, "ENV", "production").lower() == "production"
    if is_production:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Debug route disabled in production environment."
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
            "supabase_url": settings.SUPABASE_URL
        }
    except Exception as e:
        return {
            "status": "ERROR",
            "error_detail": str(e),
            "supabase_url": settings.SUPABASE_URL
        }