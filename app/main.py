import logging
from fastapi import FastAPI, Request, Header, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse, JSONResponse

from app.config import settings
from app.routers import auth, courses, archives, meetings
from app.services.auth_sso import verifier, sso_config, session_index
from app.core.mysuka_sso import new_login_transaction, SsoError

logger = logging.getLogger("uvicorn.error")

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
    Direct alias endpoint yang dipanggil portal My-SUKA untuk inisiasi SSO.
    """
    if not sso_config:
        raise HTTPException(status_code=500, detail="SSO Config not initialized")
    try:
        tx = new_login_transaction(sso_config)
        return RedirectResponse(url=tx["authorize_url"], status_code=307)
    except Exception as err:
        logger.error(f"[SSO Start Alias] Error: {err}")
        raise HTTPException(status_code=500, detail=str(err))

@app.get("/archive/sso-callback", tags=["Superapp SSO Handshake"])
async def superapp_sso_callback(code: str, state: str):
    """
    Direct alias endpoint penerima callback SSO dari portal My-SUKA.
    Redirect pengguna ke halaman frontend callback membawa authorization code.
    """
    frontend_base = getattr(settings, "FRONTEND_URL", "https://box-archivee-mlzf.vercel.app")
    target_url = f"{frontend_base}/archive/sso-callback?code={code}&state={state}"
    return RedirectResponse(url=target_url, status_code=302)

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
            if claims.sid and session_index:
                session_index.end_by_portal_sid(claims.sid, lambda sid: None)
            elif claims.sub and session_index:
                session_index.end_by_sub(claims.sub, lambda sid: None)
        return JSONResponse({"status": "success", "message": "Logout processed"})
    except SsoError:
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
                "action_url": "https://mysuka.web.id/archive/dashboard"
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