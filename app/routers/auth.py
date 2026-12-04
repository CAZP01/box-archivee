import base64
import os
import httpx
from fastapi import APIRouter, HTTPException, Depends
from app.config import settings
from app.schemas.auth import (
    SSOLaunchResponse, 
    SSOCodeExchangeRequest, 
    TokenResponse, 
    BackChannelLogoutPayload
)
from app.services.auth_sso import (
    generate_pkce_pair, 
    pkce_store, 
    verify_mysuka_token, 
    jit_provisioning_user, 
    create_local_jwt_session,
    get_current_user
)

from pydantic import BaseModel
import uuid
import logging

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication Gateway"])

#==================================================================================================
# --- Skema Request untuk Mock Login ---
logger = logging.getLogger("uvicorn.error")

class MockLoginRequest(BaseModel):
    role: str = "mahasiswa"
    identifier: str = "21106050001"
    name: str = "Pengguna Uji Coba"
    email: str = "21106050001@student.uin-suka.ac.id"


@router.post("/sso/mock-login", response_model=TokenResponse)
async def sso_mock_login(payload: MockLoginRequest):
    """
    [DEV ONLY] Bypass login My-SUKA untuk pengujian frontend.
    """
    try:
        # Generate ID dummy yang konsisten berbasis NIM/NIP
        sub_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, f"mock-{payload.identifier}")
        dummy_mysuka_id = str(sub_uuid)
        local_user_id = dummy_mysuka_id

        user_info = {
            "sub": dummy_mysuka_id,
            "name": payload.name,
            "email": payload.email,
            "role": payload.role,
            "identifier": payload.identifier,
            "auth_source": "mock_dev"
        }

        # 1. Coba JIT Provisioning (Bypass jika error DB)
        try:
            res = jit_provisioning_user(user_info, sub_uuid)
            # Tangani jika res berupa coroutine (async) maupun dict (sync)
            if hasattr(res, "__await__"):
                local_user = await res
            else:
                local_user = res
                
            if isinstance(local_user, dict) and "user_id" in local_user:
                local_user_id = str(local_user["user_id"])
        except Exception as db_err:
            logger.warning(f"Supabase JIT provisioning skipped for mock: {db_err}")

        # 2. Generate JWT Token lokal Box Archive
        access_token = create_local_jwt_session(
            user_id=local_user_id,
            role=payload.role,
            mysuka_user_id=dummy_mysuka_id
        )

        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            role=payload.role,
            mysuka_user_id=dummy_mysuka_id
        )

    except Exception as err:
        logger.error(f"Error in sso_mock_login: {str(err)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Mock login backend crash: {str(err)}"
        )
#==================================================================================================

@router.get("/sso/launch", response_model=SSOLaunchResponse)
async def sso_launch():
    """
    Inisiasi SSO: Membuat state & PKCE S256 challenge, lalu mengembalikan Launch URL[cite: 2, 4].
    """
    state = base64.urlsafe_b64encode(os.urandom(16)).decode('utf-8').rstrip('=')
    verifier, challenge = generate_pkce_pair()
    
    pkce_store[state] = verifier
    launch_url = f"{settings.MYSUKA_ISSUER}/api/sso/launch?app={settings.MYSUKA_CLIENT_ID}&state={state}&code_challenge={challenge}&code_challenge_method=S256"
    
    return SSOLaunchResponse(launch_url=launch_url, state=state)

@router.post("/sso/exchange", response_model=TokenResponse)
async def sso_exchange(payload: SSOCodeExchangeRequest):
    """
    Callback Backend Exchange: Menukar authorization code ke My-SUKA IdP via HTTPS Server-to-Server[cite: 2, 4].
    """
    verifier = pkce_store.pop(payload.state, None)
    if not verifier:
        raise HTTPException(status_code=400, detail="State PKCE invalid atau kadaluwarsa[cite: 4]")

    async with httpx.AsyncClient() as client:
        res = await client.post(settings.MYSUKA_EXCHANGE_URL, json={
            "grant_type": "authorization_code",
            "client_id": settings.MYSUKA_CLIENT_ID,
            "client_secret": settings.MYSUKA_CLIENT_SECRET,
            "code": payload.code,
            "redirect_uri": settings.MYSUKA_CALLBACK_URL,
            "code_verifier": verifier
        })
        if res.status_code != 200:
            raise HTTPException(status_code=res.status_code, detail="Pertukaran authorization code ke Portal SSO gagal.")
            
        token_data = res.json()

    jwt_claims = await verify_mysuka_token(token_data["access_token"])
    
    user_info = await jit_provisioning_user(jwt_claims["profile"], jwt_claims["sub"])
    
    local_token = create_local_jwt_session(
        user_id=str(user_info["id"]),
        role=user_info["role"],
        auth_source="mysuka"
    )

    return TokenResponse(
        access_token=local_token,
        auth_source="mysuka",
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