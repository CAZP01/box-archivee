# app/main.py
from __future__ import annotations

import json
import logging
import secrets
from urllib.parse import parse_qs

import httpx
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi import FastAPI, Header, HTTPException, Request, Response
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
        docs_url=None,
        redoc_url=None,
        openapi_url="/archive/api/openapi.json",
    )

    _SWAGGER_CACHE = {}

    async def _get_cached_asset(url: str, media_type: str) -> Response:
        if url not in _SWAGGER_CACHE:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.get(url)
                _SWAGGER_CACHE[url] = res.content
        return Response(content=_SWAGGER_CACHE[url], media_type=media_type)

    @app.get("/api/v1/swagger-ui.css", include_in_schema=False)
    async def swagger_css():
        return await _get_cached_asset(
            "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css",
            "text/css",
        )

    @app.get("/api/v1/swagger-ui-bundle.js", include_in_schema=False)
    async def swagger_js():
        return await _get_cached_asset(
            "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js",
            "application/javascript",
        )

    @app.get("/archive/api/docs", include_in_schema=False)
    async def custom_swagger_ui():
        return get_swagger_ui_html(
            openapi_url="/archive/api/openapi.json",
            title="Box Archive API - Docs",
            swagger_css_url="/archive/api/swagger-ui.css",
            swagger_js_url="/archive/api/swagger-ui-bundle.js",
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
    base = f"/{resolved_cfg.service_id}"  # "/archive"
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
        
        cookie_val = json.dumps({"state": tx["state"], "verifier": tx["verifier"], "return_to": return_to})

        r.set_cookie(
            "sso_tx",
            cookie_val,
            max_age=300,
            httponly=True,
            secure=resolved_cfg.production,
            samesite="lax",
            path="/",
        )
        
        if resolved_cfg.production:
            r.set_cookie(
                "__Host-sso_tx",
                cookie_val,
                max_age=300,
                httponly=True,
                secure=True,
                samesite="lax",
                path="/",
            )
        return r

    @app.get(f"{base}/sso-callback", tags=["Superapp SSO Handshake"])
    async def sso_callback(request: Request, code: str | None = None, state: str | None = None):
        raw_tx = (
            request.cookies.get(tx_cookie) 
            or request.cookies.get("__Host-sso_tx") 
            or request.cookies.get("sso_tx")
        )

        if not raw_tx:
            logger.warning("[SSO Callback Error] Cookie transaksi PKCE (sso_tx) tidak ditemukan pada request.")
            return PlainTextResponse("Permintaan tidak valid: Cookie transaksi sso_tx tidak ditemukan.", status_code=400, headers={"Cache-Control": "no-store"})
        
        if not code or not state:
            logger.warning(f"[SSO Callback Error] Parameter missing - code: {bool(code)}, state: {bool(state)}")
            return PlainTextResponse("Permintaan tidak valid: Parameter code atau state tidak ditemukan.", status_code=400, headers={"Cache-Control": "no-store"})

        try:
            tx = json.loads(raw_tx)
            expected_state = tx["state"]
            code_verifier = tx["verifier"]
            return_to = safe_next(tx.get("return_to"), f"{base}/dashboard")
        except (ValueError, KeyError, TypeError) as parse_err:
            logger.warning(f"[SSO Callback Error] Format cookie sso_tx rusak: {parse_err}")
            return PlainTextResponse("Transaksi tidak valid", status_code=400, headers={"Cache-Control": "no-store"})

        if not verify_state(expected_state, state):
            logger.warning(f"[SSO Callback Error] State CSRF mismatch. Expected: {expected_state}, Got: {state}")
            return PlainTextResponse("State tidak cocok", status_code=400, headers={"Cache-Control": "no-store"})

        try:
            raw_jwt = exchange_code(resolved_cfg, code, code_verifier, post=post)
            claims = resolved_verifier.verify_handoff(raw_jwt)
        except SsoError as err:
            logger.warning(f"[SSO Callback Failure] Exchange/Handoff ditolak: {err}")
            return PlainTextResponse(f"Masuk gagal ({err}). Mulai lagi dari portal.", status_code=401, headers={"Cache-Control": "no-store"})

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
        r.set_cookie("access_token", local_jwt, httponly=False, secure=resolved_cfg.production, samesite="lax", path="/")
        r.delete_cookie(tx_cookie, path="/")
        r.delete_cookie("__Host-sso_tx", path="/")
        r.delete_cookie("sso_tx", path="/")
        return r

    @app.get(f"{base}/dashboard", tags=["Superapp SSO Handshake"])
    async def dashboard(request: Request):
        s = current(request)
        return {
            "status": "authenticated",
            "user_id": s.get("user_id"),
            "sub": s.get("sub"),
            "name": s.get("name"),
            "role": s.get("local_role"),
            "auth_source": s.get("auth_source"),
            "access_token": s.get("access_token"),
        }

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

    @app.post(f"{base}/api/logout", tags=["Superapp SSO Handshake"])
    async def user_logout(request: Request):
        sid = request.cookies.get(cookie_name, "")
        if sid:
            destroy_local_session(sid)
            index.end_by_portal_sid(sid, destroy_local_session)

        r = JSONResponse({"status": "logged_out", "message": "Sesi berhasil diakhiri"}, headers={"Cache-Control": "no-store"})
        r.delete_cookie(cookie_name, path="/")
        r.delete_cookie("access_token", path="/")
        r.delete_cookie("sso_tx", path="/")
        r.delete_cookie("__Host-sso_tx", path="/")
        return r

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
                "active_count": 4,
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