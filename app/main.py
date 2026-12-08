import base64
import json
import logging
import os
from fastapi import FastAPI, Request, Header, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, JSONResponse

from app.config import settings
from app.routers import auth, courses, archives, meetings
from app.services.auth_sso import verifier, sso_config, session_index
from app.core.mysuka_sso import (
    new_login_transaction,
    verify_state,
    exchange_code,
    SsoError,
)

logger = logging.getLogger("uvicorn.error")

SUPERAPP_BASE_URL = getattr(settings, "MYSUKA_ISSUER", "https://mysuka.web.id").rstrip("/")
PKCE_COOKIE_NAME = "__Secure-archive_sso_tx" if getattr(sso_config, "production", True) else "archive_sso_tx"

app = FastAPI(
    title=getattr(settings, "PROJECT_NAME", "Box Archive API"),
    version=getattr(settings, "VERSION", "1.1.0"),
    description="Backend Box Archive - Integrated with My-SUKA Superapp SSO v1.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://mysuka.web.id",
        "https://box-archivee-mlzf.vercel.app",
        "http://localhost:5173",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(courses.router)
app.include_router(archives.router)
app.include_router(meetings.router)


@app.get("/archive/sso-start", tags=["Superapp SSO Handshake"])
async def superapp_sso_start():
    """
    Direct alias endpoint inisiasi SSO dengan penyimpanan PKCE state & verifier ke Cookie HttpOnly.
    """
    if not sso_config:
        raise HTTPException(status_code=500, detail="SSO Config not initialized")
    try:
        tx = new_login_transaction(sso_config)
        
        # Simpan payload transaksi PKCE (state & verifier) ke dalam cookie HttpOnly
        tx_payload = base64.urlsafe_b64encode(
            json.dumps({"state": tx["state"], "verifier": tx["verifier"]}).encode()
        ).decode()

        response = RedirectResponse(url=tx["authorize_url"], status_code=307)
        response.set_cookie(
            key=PKCE_COOKIE_NAME,
            value=tx_payload,
            max_age=300,  # 5 menit
            httponly=True,
            secure=getattr(sso_config, "production", True),
            samesite="lax",
            path="/archive"
        )
        return response
    except Exception as err:
        logger.error(f"[SSO Start Alias] Error: {err}")
        raise HTTPException(status_code=500, detail=str(err))


@app.get("/archive/sso-callback", tags=["Superapp SSO Handshake"])
async def superapp_sso_callback(request: Request, code: str = None, state: str = None):
    """
    Direct alias callback handler: Validasi PKCE, tukar token server-to-server, 
    dan alihkan pengguna ke dashboard utama tanpa terlempar dari domain mysuka.web.id.
    """
    if not code or not state:
        raise HTTPException(status_code=400, detail="Parameter code dan state wajib ada.")

    raw_tx_cookie = request.cookies.get(PKCE_COOKIE_NAME)
    if not raw_tx_cookie:
        raise HTTPException(status_code=400, detail="Sesi transaksi SSO tidak ditemukan atau telah kadaluwarsa.")

    try:
        tx_data = json.loads(base64.urlsafe_b64decode(raw_tx_cookie.encode()).decode())
        saved_state = tx_data.get("state")
        code_verifier = tx_data.get("verifier")
    except Exception:
        raise HTTPException(status_code=400, detail="Format cookie transaksi SSO tidak valid.")

    if not verify_state(saved_state, state):
        raise HTTPException(status_code=400, detail="State CSRF mismatch.")

    try:
        # Penukaran Code -> Handoff JWT di Server Backend
        handoff_jwt = exchange_code(sso_config, code=code, code_verifier=code_verifier)
        claims = verifier.verify_handoff(handoff_jwt)
    except SsoError as e:
        logger.error(f"[SSO Callback Exchange Failed] {e}")
        raise HTTPException(status_code=401, detail=f"Otentikasi SSO Gagal: {str(e)}")

    # Daftarkan Sesi Lokal
    local_session_id = f"sess_{claims.sub}_{int(request.state.time if hasattr(request.state, 'time') else 0)}"
    if session_index:
        session_index.bind(
            local_session_id=local_session_id,
            portal_sid=claims.sid,
            sub=claims.sub,
            auth_source="mysuka"
        )

    # Redireksi pengguna ke dashboard di portal utama
    target_dashboard = f"{SUPERAPP_BASE_URL}/archive/dashboard"
    response = RedirectResponse(url=target_dashboard, status_code=302)

    # Bersihkan cookie transaksi PKCE
    response.delete_cookie(key=PKCE_COOKIE_NAME, path="/archive")

    # Set JWT Token Cookie / Query Params agar dibaca oleh frontend AuthContext
    response.set_cookie(
        key="access_token",
        value=handoff_jwt,
        httponly=False,
        secure=getattr(sso_config, "production", True),
        samesite="lax",
        path="/archive"
    )
    return response


@app.post("/archive/api/backchannel-logout", tags=["Superapp SSO Handshake"])
async def superapp_backchannel_logout(
    request: Request,
    logout_token: str = Form(None)
):
    """
    Direct alias endpoint untuk penerimaan sinyal pencabutan sesi server-to-server (Kontrak § 9.4).
    """
    token_str = logout_token
    if not token_str:
        try:
            body = await request.json()
            token_str = body.get("logout_token")
        except Exception:
            pass

    if not token_str:
        return JSONResponse({"error": "invalid_request"}, status_code=400)

    try:
        if verifier:
            claims = verifier.verify_logout(token_str)
            invalidated_count = 0
            
            def destroy_session(sid: str):
                logger.info(f"[Backchannel Logout] Sesi dicabut: {sid}")

            if claims.sid and session_index:
                invalidated_count = session_index.end_by_portal_sid(claims.sid, destroy_session)
            elif claims.sub and session_index:
                invalidated_count = session_index.end_by_sub(claims.sub, destroy_session)
                
            return JSONResponse({"status": "success", "invalidated_sessions": invalidated_count})
            
        return JSONResponse({"status": "success", "message": "Logout processed"})
    except SsoError as err:
        logger.error(f"[Backchannel Logout Failed] {err}")
        return JSONResponse({"error": "invalid_request"}, status_code=400)


@app.get("/archive/api/widget/summary", tags=["Superapp Widget"])
async def superapp_widget_summary(authorization: str = Header(default=None)):
    """
    Endpoint ringkasan widget yang dipanggil oleh Dashboard Portal My-SUKA.
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Unauthenticated")

    token = authorization[7:].strip()
    try:
        if verifier:
            verifier.verify_widget(token)
        
        return {
            "status": "success",
            "data": {
                "summary_title": "Box Archive Perkuliahan",
                "active_count": 4,
                "count_label": "Mata Kuliah Aktif",
                "recent_items": [],
                "action_url": f"{SUPERAPP_BASE_URL}/archive/dashboard"
            }
        }
    except SsoError:
        raise HTTPException(status_code=401, detail="Unauthenticated")


@app.get("/", tags=["Health Check"])
@app.get("/archive/health", tags=["Health Check"])
async def root():
    return {
        "system": getattr(settings, "PROJECT_NAME", "Box Archive API"),
        "status": "online",
        "sso_client_id": getattr(settings, "MYSUKA_CLIENT_ID", "archive"),
        "sso_issuer": getattr(settings, "MYSUKA_ISSUER", "https://mysuka.web.id")
    }