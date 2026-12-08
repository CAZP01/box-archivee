from __future__ import annotations

import json
import logging
import secrets
from urllib.parse import parse_qs

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse

from app.config import settings
from app.core.mysuka_sso import (
    CentralSessionSync,
    SessionIndex,
    SsoConfig,
    SsoError,
    Verifier,
    exchange_code,
    new_login_transaction,
    safe_next,
    security_headers,
    session_cookie,
    verify_state,
)
from app.routers import archives, auth, courses, meetings
from app.services.auth_sso import create_local_jwt_session, jit_provisioning_user

logger = logging.getLogger("uvicorn.error")


def create_app(
    cfg: SsoConfig | None = None,
    *,
    verifier: Verifier | None = None,
    sync: CentralSessionSync | None = None,
    sensitive: bool = False,
    post=None,
) -> FastAPI:
    resolved_cfg = cfg or SsoConfig.from_env()
    resolved_verifier = verifier or Verifier(resolved_cfg)
    resolved_sync = sync or CentralSessionSync(resolved_cfg, post=post)

    app = FastAPI(
        title=getattr(settings, "PROJECT_NAME", "Box Archive API"),
        version=getattr(settings, "VERSION", "1.1.0"),
        description="Backend Box Archive - Integrated with My-SUKA Superapp SSO v1.1.0",
        docs_url=None if resolved_cfg.production else "/docs",
        redoc_url=None if resolved_cfg.production else "/redoc",
        openapi_url=None if resolved_cfg.production else "/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            resolved_cfg.issuer,
            "https://mysuka.web.id",
            "https://box-archivee-mlzf.vercel.app",
            "http://localhost:5173",
            "http://localhost:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    sessions: dict[str, dict] = {}
    index = SessionIndex()
    base = f"/{resolved_cfg.service_id}"
    cookie_name, cookie_kw = session_cookie(resolved_cfg, path="/")
    tx_cookie = "__Host-sso_tx" if resolved_cfg.production else "sso_tx"

    @app.middleware("http")
    async def headers_and_session(request: Request, call_next):
        resp = await call_next(request)
        for k, v in security_headers(sensitive=sensitive, hsts=resolved_cfg.production).items():
            resp.headers.setdefault(k, v)
        return resp

    def destroy_local_session(session_id: str) -> None:
        sessions.pop(session_id, None)

    def current(request: Request) -> dict:
        sid = request.cookies.get(cookie_name, "")
        s = sessions.get(sid)
        if not s:
            raise HTTPException(status_code=401, detail="unauthenticated")
        if s.get("auth_source") == "mysuka":
            if not resolved_sync.check_session(s["portal_sid"], s["sub"]):
                sessions.pop(sid, None)
                raise HTTPException(status_code=401, detail="session_expired")
            resolved_sync.report_activity(s["portal_sid"], s["sub"])
        return s

    app.include_router(auth.router)
    app.include_router(courses.router)
    app.include_router(archives.router)
    app.include_router(meetings.router)

    @app.get(f"{base}/sso-start", tags=["Superapp SSO Handshake"])
    async def sso_start(request: Request, next: str | None = None):
        existing_sid = request.cookies.get(cookie_name, "")
        existing = sessions.get(existing_sid)
        if existing and existing.get("auth_source") == "mysuka":
            if resolved_sync.check_session(existing["portal_sid"], existing["sub"]):
                return RedirectResponse(f"{base}/dashboard", status_code=302, headers={"Cache-Control": "no-store"})
            sessions.pop(existing_sid, None)

        tx = new_login_transaction(resolved_cfg)
        return_to = safe_next(next, f"{base}/dashboard")
        if not return_to.startswith(f"{base}/"):
            return_to = f"{base}/dashboard"

        r = RedirectResponse(tx["authorize_url"], status_code=302, headers={"Cache-Control": "no-store"})
        r.set_cookie(
            tx_cookie,
            json.dumps({"state": tx["state"], "verifier": tx["verifier"], "return_to": return_to}),
            max_age=300,
            httponly=True,
            secure=resolved_cfg.production,
            samesite="lax",
            path="/",
        )
        return r

    @app.get(f"{base}/sso-callback", tags=["Superapp SSO Handshake"])
    async def sso_callback(request: Request, code: str | None = None, state: str | None = None):
        raw_tx = request.cookies.get(tx_cookie)
        if not raw_tx or not code or not state:
            return PlainTextResponse("Permintaan tidak valid", status_code=400, headers={"Cache-Control": "no-store"})

        try:
            tx = json.loads(raw_tx)
            expected_state = tx["state"]
            code_verifier = tx["verifier"]
            return_to = safe_next(tx.get("return_to"), f"{base}/dashboard")
        except (ValueError, KeyError, TypeError):
            return PlainTextResponse("Transaksi tidak valid", status_code=400, headers={"Cache-Control": "no-store"})

        if not verify_state(expected_state, state):
            return PlainTextResponse("State tidak cocok", status_code=400, headers={"Cache-Control": "no-store"})

        try:
            raw_jwt = exchange_code(resolved_cfg, code, code_verifier, post=post)
            claims = resolved_verifier.verify_handoff(raw_jwt)
        except SsoError as err:
            logger.warning(f"[SSO Callback] Gagal tukar/verifikasi handoff: {err}")
            return PlainTextResponse("Masuk gagal. Mulai lagi dari portal.", status_code=401, headers={"Cache-Control": "no-store"})

        internal_user_id, display_nama = jit_provisioning_user(claims)
        role = (claims.role or "mahasiswa").lower()
        local_jwt = create_local_jwt_session(
            user_id=internal_user_id,
            role=role,
            mysuka_user_id=claims.sub,
            name=display_nama,
            auth_source="mysuka",
            sid=claims.sid,
        )

        local_id = secrets.token_urlsafe(32)
        sessions[local_id] = {
            "sub": claims.sub,
            "user_id": internal_user_id,
            "name": display_nama,
            "profile": claims.profile,
            "local_role": role,
            "portal_sid": claims.sid,
            "auth_source": "mysuka",
            "access_token": local_jwt,
        }
        index.bind(local_id, claims.sid, sub=claims.sub, auth_source="mysuka")

        target = return_to if return_to.startswith(f"{base}/") else f"{base}/dashboard"
        r = RedirectResponse(target, status_code=303, headers={"Cache-Control": "no-store"})
        r.set_cookie(cookie_name, local_id, **cookie_kw)
        r.delete_cookie(tx_cookie, path="/")
        return r

    @app.get(f"{base}/dashboard", tags=["Superapp SSO Handshake"])
    async def dashboard(request: Request):
        s = current(request)
        return RedirectResponse(f"{resolved_cfg.issuer}{base}/dashboard", status_code=302, headers={"Cache-Control": "no-store"}) if False else {
            "status": "authenticated",
            "user_id": s.get("user_id"),
            "sub": s.get("sub"),
            "name": s.get("name"),
            "role": s.get("local_role"),
            "auth_source": s.get("auth_source"),
            "access_token": s.get("access_token"),
        }

    @app.post(f"{base}/api/logout", tags=["Superapp SSO Handshake"])
    async def local_logout(request: Request):
        sid = request.cookies.get(cookie_name, "")
        s = sessions.get(sid)
        if s and s.get("auth_source") == "local":
            sessions.pop(sid, None)
        r = JSONResponse({"success": True}, headers={"Cache-Control": "no-store"})
        r.delete_cookie(cookie_name, path="/")
        return r

    @app.post(f"{base}/api/backchannel-logout", tags=["Superapp SSO Handshake"])
    async def backchannel_logout(request: Request):
        raw = await request.body()
        if len(raw) > 8192:
            return JSONResponse({"error": "invalid_request"}, status_code=400, headers={"Cache-Control": "no-store"})

        content_type = request.headers.get("content-type", "").lower()
        logout_token = ""
        if "application/json" in content_type:
            try:
                body = json.loads(raw.decode("utf-8"))
                logout_token = body.get("logout_token", "") if isinstance(body, dict) else ""
            except (ValueError, UnicodeDecodeError):
                logout_token = ""
        else:
            values = parse_qs(raw.decode("ascii", "ignore")).get("logout_token", [])
            if len(values) == 1:
                logout_token = values[0]

        try:
            claims = resolved_verifier.verify_logout(logout_token)
        except SsoError:
            return JSONResponse({"error": "invalid_request"}, status_code=400, headers={"Cache-Control": "no-store"})

        index.end_by_portal_sid(claims.sid, destroy_local_session)
        if claims.sub:
            index.end_by_sub(claims.sub, destroy_local_session)
        return JSONResponse({}, headers={"Cache-Control": "no-store"})

    @app.get(f"{base}/api/widget/summary", tags=["Superapp Widget"])
    async def widget(authorization: str | None = Header(default=None)):
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(status_code=401, detail="unauthenticated")
        try:
            resolved_verifier.verify_widget(authorization[7:].strip())
        except SsoError:
            raise HTTPException(status_code=401, detail="unauthenticated") from None
        return {
            "status": "success",
            "data": {
                "summary_title": "Box Archive Perkuliahan",
                "active_count": 0,
                "count_label": "Mata Kuliah Aktif",
                "recent_items": [],
                "action_url": f"{base}/dashboard",
            },
        }

    @app.get(f"{base}/me", tags=["Superapp SSO Handshake"])
    async def me(request: Request):
        s = current(request)
        return {
            "id": s["sub"],
            "role": s["local_role"],
            "auth_source": s["auth_source"],
            "profile": s["profile"],
        }

    @app.get("/", tags=["Health Check"])
    @app.get(f"{base}/health", tags=["Health Check"])
    async def root():
        return {
            "system": getattr(settings, "PROJECT_NAME", "Box Archive API"),
            "status": "online",
            "sso_client_id": resolved_cfg.service_id,
            "sso_issuer": resolved_cfg.issuer,
        }

    return app


app = create_app()