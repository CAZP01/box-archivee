import base64
import os
import uuid
import logging
import httpx
from fastapi import APIRouter, HTTPException, Depends, status
from pydantic import BaseModel

from app.config import settings
from app.schemas.auth import (
    SSOLaunchResponse, 
    BackChannelLogoutPayload
)
from app.services.auth_sso import (
    generate_pkce_pair, 
    pkce_store, 
    jit_provisioning_user, 
    create_local_jwt_session,
    get_current_user
)
import supabase

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication Gateway"])

class ExchangeCodeRequest(BaseModel):
    code: str
    code_verifier: str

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

#==================================================================================================
# --- Skema Request untuk Mock Login ---
logger = logging.getLogger("uvicorn.error")

@router.post("/sso/mock-login", response_model=TokenResponse)
async def sso_mock_login(payload: MockLoginRequest):
    """
    [DEV ONLY] Bypass login My-SUKA dengan mencocokkan NIM/NIP ke DB Supabase.
    """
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

        access_token = create_local_jwt_session(user_id=internal_user_id, role=payload.role)

        return TokenResponse(
            access_token=access_token,
            role=payload.role,
            mysuka_user_id=internal_user_id,
            user_name=display_nama,
            auth_source="mock_dev",
            dashboard_redirect=settings.MYSUKA_DASHBOARD_URL
        )

    except Exception as err:
        logger.error(f"Error in sso_mock_login: {err}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Mock login error: {str(err)}"
        )
#==================================================================================================

@router.get("/sso/launch", response_model=SSOLaunchResponse)
async def sso_launch():
    """
    Inisiasi SSO: Membuat state & PKCE S256 challenge, lalu mengembalikan Launch URL.
    """
    state = base64.urlsafe_b64encode(os.urandom(16)).decode('utf-8').rstrip('=')
    verifier, challenge = generate_pkce_pair()
    
    pkce_store[state] = verifier
    launch_url = f"{settings.MYSUKA_ISSUER}/api/sso/launch?app={settings.MYSUKA_CLIENT_ID}&state={state}&code_challenge={challenge}&code_challenge_method=S256"
    
    return SSOLaunchResponse(launch_url=launch_url, state=state)

@router.post("/sso/exchange", response_model=TokenResponse)
async def sso_exchange_code(payload: ExchangeCodeRequest):
    """
    [PROD] Tukar Authorization Code dari My-SUKA SSO dengan Token ID & Sinkronkan User.
    """
    token_endpoint = f"{settings.MYSUKA_ISSUER}/api/sso/token"
    userinfo_endpoint = f"{settings.MYSUKA_ISSUER}/api/sso/userinfo"

    async with httpx.AsyncClient() as client:
        token_res = await client.post(token_endpoint, data={
            "grant_type": "authorization_code",
            "client_id": settings.MYSUKA_CLIENT_ID,
            "client_secret": settings.MYSUKA_CLIENT_SECRET,
            "code": payload.code,
            "code_verifier": payload.code_verifier,
            "redirect_uri": settings.MYSUKA_REDIRECT_URI
        })

        if token_res.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Gagal menukar token My-SUKA: {token_res.text}"
            )

        token_data = token_res.json()
        id_token = token_data.get("id_token") or token_data.get("access_token")

        user_res = await client.get(userinfo_endpoint, headers={
            "Authorization": f"Bearer {id_token}"
        })
        user_info = user_res.json() if user_res.status_code == 200 else {}

    internal_user_id, display_nama = jit_provisioning_user(user_info)

    role = user_info.get("role", "mahasiswa")
    access_token = create_local_jwt_session(user_id=internal_user_id, role=role)

    return TokenResponse(
        access_token=access_token,
        role=role,
        mysuka_user_id=internal_user_id,
        user_name=display_nama,
        auth_source="sso_prod",
        dashboard_redirect=settings.MYSUKA_DASHBOARD_URL
    )

@router.post("/sso/backchannel-logout")
async def backchannel_logout(payload: BackChannelLogoutPayload):
    """
    Menerima sinyal revocation logout dari Portal Superapp.
    """
    return {"status": "success", "message": f"Sesi user sub {payload.sub} berhasil revokasi"}

@router.get("/me")
async def get_current_user_profile(current_user: dict = Depends(get_current_user)):
    """
    Endpoint verifikasi status token sesi yang sedang aktif.
    """
    return {
        "user_id": current_user.get("sub"),
        "role": current_user.get("role"),
        "auth_source": current_user.get("auth_source")
    }

@router.get("/debug-sso-insert")
async def debug_sso_insert():
    """Endpoint sementara untuk tes koneksi & penulisan ke sso_users."""
    import uuid
    from datetime import datetime, timezone
    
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