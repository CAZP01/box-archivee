"""Kit keamanan SSO My-SUKA untuk backend layanan (Python / FastAPI / Starlette / Flask).

Mematuhi Kontrak SSO Final v1.1.0: RS256, JWKS dengan kid wajib, iss, aud == client_id,
typ (mysuka_sso / mysuka_widget / mysuka_backchannel_logout), service_id, sub,
profile.status == "active", umur token maks 60 detik, jti sekali pakai, PKCE S256 + state,
dan sinkronisasi sesi pusat.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Protocol
from urllib.parse import urlencode, urlparse

import jwt
from jwt import PyJWKClient

__all__ = [
    "BACKCHANNEL_EVENT",
    "MAX_TOKEN_LIFETIME",
    "LEEWAY",
    "SsoConfig",
    "SsoError",
    "Claims",
    "MemoryReplayCache",
    "RedisReplayCache",
    "SessionIndex",
    "CentralSessionSync",
    "Verifier",
    "new_pkce",
    "new_login_transaction",
    "verify_state",
    "exchange_code",
    "session_cookie",
    "security_headers",
    "safe_next",
]

BACKCHANNEL_EVENT = "http://schemas.openid.net/event/backchannel-logout"
MAX_TOKEN_LIFETIME = 60
LEEWAY = 30


class SsoError(Exception):
    """Token/kode/konfigurasi tidak sah. Pesan aman untuk log (tanpa token); jangan diteruskan ke pengguna."""


def _clean_url_str(url: str) -> str:
    """Membersihkan spasi, duplikasi skema (https://https://), dan trailing slash."""
    if not url:
        return ""
    cleaned = url.strip()
    while cleaned.startswith("https://https://") or cleaned.startswith("http://https://") or cleaned.startswith("http://http://"):
        cleaned = re.sub(r"^(https?://)+", "https://", cleaned)
    if not cleaned.startswith("http://") and not cleaned.startswith("https://"):
        cleaned = "https://" + cleaned
    return cleaned.rstrip("/")


def _validate_url(name: str, url: str, production: bool) -> None:
    u = urlparse(url)
    if u.scheme not in ("https", "http") or not u.netloc:
        raise SsoError(f"{name} bukan URL yang valid: {url}")
    if production and u.scheme != "https" and u.hostname not in ("localhost", "127.0.0.1", "portal-api"):
        raise SsoError(f"{name} wajib https di produksi: {url}")


@dataclass(frozen=True)
class SsoConfig:
    service_id: str          # client_id layanan di portal, misal "archive"
    issuer: str              # MYSUKA_ISSUER / SSO_ISSUER
    jwks_url: str            # MYSUKA_JWKS_URL / SSO_JWKS_URL
    exchange_url: str        # {issuer}/api/sso/exchange
    client_secret: str       # MYSUKA_CLIENT_SECRET / SSO_CLIENT_SECRET (>= 32 karakter)
    callback_url: str        # MYSUKA_CALLBACK_URL / SSO_CALLBACK_URL
    session_check_url: str = ""
    session_activity_url: str = ""
    production: bool = True

    def __post_init__(self) -> None:
        base = self.issuer.rstrip("/")
        if not self.session_check_url:
            object.__setattr__(self, "session_check_url", f"{base}/api/sso/session/check")
        if not self.session_activity_url:
            object.__setattr__(self, "session_activity_url", f"{base}/api/sso/session/activity")

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "SsoConfig":
        e = os.environ if env is None else env
        service_id = e.get("MYSUKA_CLIENT_ID") or e.get("SSO_SERVICE_ID") or "archive"
        issuer = _clean_url_str(e.get("MYSUKA_ISSUER") or e.get("SSO_ISSUER") or "https://mysuka.web.id")
        client_secret = e.get("MYSUKA_CLIENT_SECRET") or e.get("SSO_CLIENT_SECRET") or ""
        
        # Default callback persis sesuai spesifikasi Superapp My-SUKA v1.1.0
        raw_callback = e.get("MYSUKA_CALLBACK_URL") or e.get("SSO_CALLBACK_URL") or ""
        if not raw_callback:
            raw_callback = f"{issuer}/archive/sso-callback"
        
        callback_url = _clean_url_str(raw_callback)
        jwks_url = _clean_url_str(e.get("MYSUKA_JWKS_URL") or e.get("SSO_JWKS_URL") or f"{issuer}/.well-known/jwks.json")
        exchange_url = _clean_url_str(e.get("MYSUKA_EXCHANGE_URL") or e.get("SSO_EXCHANGE_URL") or f"{issuer}/api/sso/exchange")
        check_url = _clean_url_str(e.get("MYSUKA_SESSION_CHECK_URL") or e.get("SSO_SESSION_CHECK_URL") or f"{issuer}/api/sso/session/check")
        activity_url = _clean_url_str(e.get("MYSUKA_SESSION_ACTIVITY_URL") or e.get("SSO_SESSION_ACTIVITY_URL") or f"{issuer}/api/sso/session/activity")
        
        missing = [
            name
            for name, val in (
                ("MYSUKA_CLIENT_ID", service_id),
                ("MYSUKA_ISSUER", issuer),
                ("MYSUKA_CLIENT_SECRET", client_secret),
                ("MYSUKA_CALLBACK_URL", callback_url),
            )
            if not val
        ]
        if missing:
            raise SsoError(f"Environment belum lengkap: {', '.join(missing)}")
            
        cfg = cls(
            service_id=service_id,
            issuer=issuer,
            jwks_url=jwks_url,
            exchange_url=exchange_url,
            client_secret=client_secret,
            callback_url=callback_url,
            session_check_url=check_url,
            session_activity_url=activity_url,
            production=e.get("ENV", "production").lower() not in ("development", "test"),
        )
        cfg.validate()
        return cfg

    def validate(self) -> None:
        if not self.service_id:
            raise SsoError("MYSUKA_CLIENT_ID wajib diisi")
        if len(self.client_secret) < 32:
            raise SsoError("MYSUKA_CLIENT_SECRET minimal 32 karakter")
        for name, url in (
            ("MYSUKA_ISSUER", self.issuer),
            ("MYSUKA_JWKS_URL", self.jwks_url),
            ("MYSUKA_EXCHANGE_URL", self.exchange_url),
            ("MYSUKA_CALLBACK_URL", self.callback_url),
            ("MYSUKA_SESSION_CHECK_URL", self.session_check_url),
            ("MYSUKA_SESSION_ACTIVITY_URL", self.session_activity_url),
        ):
            _validate_url(name, url, self.production)


class ReplayCache(Protocol):
    def seen_before(self, key: str, ttl: int) -> bool:
        """Atomik: True bila `key` sudah pernah dicatat; bila belum, catat selama `ttl` detik dan kembalikan False."""


class MemoryReplayCache:
    """Per proses. Untuk >1 worker/replika gunakan RedisReplayCache."""

    def __init__(self, max_entries: int = 50_000) -> None:
        self._lock, self._seen, self._max = threading.Lock(), {}, max_entries

    def seen_before(self, key: str, ttl: int) -> bool:
        now = time.time()
        with self._lock:
            if len(self._seen) >= self._max:
                for k in [k for k, exp in self._seen.items() if exp <= now]:
                    del self._seen[k]
                while len(self._seen) >= self._max:
                    del self._seen[next(iter(self._seen))]
            exp = self._seen.get(key)
            if exp is not None and exp > now:
                return True
            self._seen[key] = now + ttl
            return False


class RedisReplayCache:
    def __init__(self, client: Any, prefix: str = "sso:jti:") -> None:
        self.r, self.prefix = client, prefix

    def seen_before(self, key: str, ttl: int) -> bool:
        return self.r.set(self.prefix + key, "1", nx=True, ex=ttl) is None


class SessionIndex:
    """Memetakan `portal_sid` dan `sub` -> sesi lokal khusus `auth_source='mysuka'`, 
    sehingga back-channel logout tidak akan membatalkan sesi akun lokal dev."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._by_portal: dict[str, set[str]] = {}
        self._by_sub: dict[str, set[str]] = {}
        self._meta: dict[str, tuple[str, str | None]] = {}

    def bind(
        self,
        local_session_id: str,
        portal_sid: str,
        *,
        sub: str | None = None,
        auth_source: str = "mysuka",
    ) -> None:
        if auth_source != "mysuka":
            return
        with self._lock:
            self._by_portal.setdefault(portal_sid, set()).add(local_session_id)
            if sub:
                self._by_sub.setdefault(sub, set()).add(local_session_id)
            self._meta[local_session_id] = (portal_sid, sub)

    def _remove_ids(self, ids: set[str]) -> None:
        for sid in ids:
            meta = self._meta.pop(sid, None)
            if not meta:
                continue
            psid, sub = meta
            pset = self._by_portal.get(psid)
            if pset:
                pset.discard(sid)
                if not pset:
                    self._by_portal.pop(psid, None)
            if sub:
                sset = self._by_sub.get(sub)
                if sset:
                    sset.discard(sid)
                    if not sset:
                        self._by_sub.pop(sub, None)

    def end_by_portal_sid(self, portal_sid: str, destroy: Callable[[str], None]) -> int:
        with self._lock:
            ids = set(self._by_portal.get(portal_sid, set()))
            self._remove_ids(ids)
        for i in ids:
            destroy(i)
        return len(ids)

    def end_by_sub(self, sub: str, destroy: Callable[[str], None]) -> int:
        with self._lock:
            ids = set(self._by_sub.get(sub, set()))
            self._remove_ids(ids)
        for i in ids:
            destroy(i)
        return len(ids)


@dataclass(frozen=True)
class Claims:
    sub: str
    sid: str
    service_id: str
    profile: dict[str, Any]
    role: str | None
    user: dict[str, Any]
    jti: str
    raw: dict[str, Any]


class Verifier:
    def __init__(self, cfg: SsoConfig, replay: ReplayCache | None = None, jwks_client: Any | None = None) -> None:
        cfg.validate()
        self.cfg = cfg
        self.replay = replay or MemoryReplayCache()
        # Header User-Agent agar tidak diblokir oleh WAF/Cloudflare mysuka.web.id
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) BoxArchive/1.1.0"}
        self._jwks = jwks_client or PyJWKClient(
            cfg.jwks_url, 
            cache_keys=True, 
            lifespan=3600, 
            timeout=10,
            headers=headers
        )

    def _get_signing_key_httpx_fallback(self, token: str):
        """Fallback jika PyJWKClient (urllib) diblokir: ambil JWKS menggunakan httpx."""
        import httpx
        from jwt import PyJWKSet
        
        try:
            res = httpx.get(
                self.cfg.jwks_url, 
                timeout=10.0, 
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) BoxArchive/1.1.0"}
            )
            if res.status_code != 200:
                raise SsoError(f"Gagal mengambil JWKS via httpx (HTTP {res.status_code})")
            
            jwks_data = res.json()
            jwk_set = PyJWKSet.from_dict(jwks_data)
            
            header = jwt.get_unverified_header(token)
            kid = header.get("kid")
            for jwk in jwk_set.keys:
                if jwk.key_id == kid:
                    return jwk.key
            raise SsoError(f"Key ID (kid '{kid}') tidak ditemukan pada JWKS Superapp")
        except Exception as exc:
            if isinstance(exc, SsoError):
                raise
            raise SsoError(f"Fallback JWKS httpx gagal: {type(exc).__name__} - {exc}") from exc

    def _decode(self, token: str) -> dict[str, Any]:
        if not isinstance(token, str) or not token or len(token) > 8192:
            raise SsoError("Token kosong atau terlalu panjang")
        try:
            header = jwt.get_unverified_header(token)
            if header.get("alg") != "RS256":
                raise SsoError("Algoritma bukan RS256")
            if not isinstance(header.get("kid"), str) or not header["kid"]:
                raise SsoError("Attribute kid tidak valid")
            
            # Coba ambil signing key via PyJWKClient (urllib)
            try:
                key = self._jwks.get_signing_key_from_jwt(token).key
            except Exception:
                # Fallback ke httpx jika PyJWKClient mengalami koneksi error/403
                key = self._get_signing_key_httpx_fallback(token)

            payload = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=self.cfg.issuer,
                audience=self.cfg.service_id,
                leeway=LEEWAY,
                options={"require": ["exp", "iat", "iss", "aud", "sub", "jti"]},
            )
        except SsoError:
            raise
        except jwt.PyJWTError as exc:
            raise SsoError(f"Token ditolak: {type(exc).__name__}") from exc
        except Exception as exc:  # noqa: BLE001
            raise SsoError(f"Verifikasi gagal: {type(exc).__name__}") from exc

        # Validasi aud fleksibel (string atau array)
        aud = payload.get("aud")
        if isinstance(aud, list):
            if self.cfg.service_id not in aud:
                raise SsoError("Audience (aud) tidak mencakup layanan ini")
        elif aud != self.cfg.service_id:
            raise SsoError("Audience (aud) bukan layanan ini")

        sub = payload.get("sub")
        jti = payload.get("jti")
        if not isinstance(jti, str) or not isinstance(sub, str) or not sub.strip():
            raise SsoError("Klaim jti atau sub tidak valid")

        if payload["iat"] > time.time() + LEEWAY:
            raise SsoError("Attribute iat berada di masa depan")
        if payload["exp"] - payload["iat"] > MAX_TOKEN_LIFETIME:
            raise SsoError("Umur token melebihi batas 60 detik")
        return payload

    def _claims(self, payload: dict[str, Any]) -> Claims:
        profile = payload.get("profile") if isinstance(payload.get("profile"), dict) else {}
        return Claims(
            sub=payload["sub"],
            sid=str(payload.get("sid", "")),
            service_id=str(payload.get("service_id", self.cfg.service_id)),
            profile=profile,
            role=profile.get("role"),
            user=profile,
            jti=payload["jti"],
            raw=payload,
        )

    def _once(self, payload: dict[str, Any], scope: str) -> None:
        ttl = max(1, int(payload["exp"] - time.time()) + LEEWAY + 1)
        if self.replay.seen_before(f"{scope}:{payload['jti']}", ttl):
            raise SsoError("Token jti sudah pernah digunakan (replay attack)")

    def verify_handoff(self, token: str) -> Claims:
        """JWT hasil POST /api/sso/exchange. Sekali pakai."""
        p = self._decode(token)
        if p.get("typ") != "mysuka_sso" or p.get("service_id") != self.cfg.service_id:
            raise SsoError("Bukan token handoff untuk layanan ini")
        if not isinstance(p.get("sid"), str) or not p["sid"]:
            raise SsoError("Attribute sid tidak ada")
        profile = p.get("profile")
        if not isinstance(profile, dict) or profile.get("status") != "active":
            raise SsoError("Status profil pengguna tidak aktif")
        self._once(p, "handoff")
        return self._claims(p)

    def verify_widget(self, token: str) -> Claims:
        """Bearer token pada GET /archive/api/widget/summary."""
        p = self._decode(token)
        if p.get("typ") != "mysuka_widget" or p.get("service_id") != self.cfg.service_id:
            raise SsoError("Bukan token widget untuk layanan ini")
        profile = p.get("profile")
        if not isinstance(profile, dict) or profile.get("status") != "active":
            raise SsoError("Status profil pengguna tidak aktif")
        return self._claims(p)

    def verify_logout(self, token: str) -> Claims:
        """logout_token pada POST /archive/api/backchannel-logout (Kontrak § 9.4)."""
        p = self._decode(token)
        if p.get("typ") != "mysuka_backchannel_logout":
            raise SsoError("Bukan token backchannel logout")
        if not isinstance(p.get("sid"), str) or not p["sid"]:
            raise SsoError("Attribute sid tidak ada")
        self._once(p, "logout")
        return self._claims(p)


def new_pkce() -> tuple[str, str]:
    """Menghasilkan (code_verifier, code_challenge S256)."""
    verifier = secrets.token_urlsafe(48)
    return verifier, base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")


def new_login_transaction(cfg: SsoConfig) -> dict[str, str]:
    """Buat transaksi PKCE S256 + state dan URL otorisasi My-SUKA."""
    state = secrets.token_urlsafe(32)
    verifier, challenge = new_pkce()
    query = urlencode(
        {
            "app": cfg.service_id,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "redirect_uri": cfg.callback_url,
        }
    )
    return {
        "state": state,
        "verifier": verifier,
        "challenge": challenge,
        "authorize_url": f"{cfg.issuer}/api/sso/launch?{query}",
    }


def verify_state(expected_state: str | None, received_state: str | None) -> bool:
    if not isinstance(expected_state, str) or not isinstance(received_state, str) or not expected_state or not received_state:
        return False
    return hmac.compare_digest(expected_state.encode(), received_state.encode())


def exchange_code(cfg: SsoConfig, code: str, code_verifier: str, *, post: Callable[..., Any] | None = None) -> str:
    """Tukar authorization code dengan Handoff JWT secara server-to-server."""
    if not isinstance(code, str) or not (20 <= len(code) <= 200):
        raise SsoError("Parameter code tidak valid")
    if not isinstance(code_verifier, str) or len(code_verifier) < 43:
        raise SsoError("Parameter code_verifier tidak valid")
    import httpx

    body = {
        "grant_type": "authorization_code",
        "client_id": cfg.service_id,
        "client_secret": cfg.client_secret,
        "code": code,
        "redirect_uri": cfg.callback_url,
        "code_verifier": code_verifier,
    }
    try:
        res = (post or httpx.post)(cfg.exchange_url, json=body, timeout=5.0, follow_redirects=False)
    except Exception as exc:  # noqa: BLE001
        raise SsoError(f"Gagal menghubungi server exchange: {type(exc).__name__}") from exc
    if res.status_code != 200:
        raise SsoError(f"Permintaan exchange ditolak (HTTP {res.status_code})")
    data = res.json()
    token = data.get("access_token") if isinstance(data, dict) else None
    if not isinstance(token, str) or data.get("token_type") != "Bearer":
        raise SsoError("Respons exchange dari server IdP tidak valid")
    return token


class CentralSessionSync:
    """Klien sinkronisasi idle timeout pusat dengan caching lokal dan throttling aktivitas."""

    def __init__(
        self,
        cfg: SsoConfig,
        *,
        check_interval_seconds: int = 60,
        activity_throttle_seconds: int = 60,
        post: Callable[..., Any] | None = None,
    ) -> None:
        self.cfg = cfg
        self.check_interval = max(1, min(int(check_interval_seconds), 300))
        self.activity_throttle = max(1, int(activity_throttle_seconds))
        self._post = post
        self._lock = threading.Lock()
        self._check_cache: dict[str, float] = {}
        self._last_activity: dict[str, float] = {}

    def _call(self, url: str, sid: str, sub: str) -> dict[str, Any] | None:
        import httpx

        try:
            res = (self._post or httpx.post)(
                url,
                json={"client_id": self.cfg.service_id, "client_secret": self.cfg.client_secret, "sid": sid, "sub": sub},
                timeout=3.0,
                follow_redirects=False,
            )
            if res.status_code != 200:
                return None
            data = res.json()
            return data if isinstance(data, dict) else None
        except Exception:  # noqa: BLE001
            return None

    def check_session(self, sid: str, sub: str, *, force: bool = False) -> bool:
        now = time.monotonic()
        if not force:
            with self._lock:
                exp = self._check_cache.get(sid)
                if exp is not None and exp > now:
                    return True
        data = self._call(self.cfg.session_check_url, sid, sub)
        active = bool(data and data.get("active") is True)
        with self._lock:
            if active:
                self._check_cache[sid] = now + self.check_interval
            else:
                self._check_cache.pop(sid, None)
        return active

    def report_activity(self, sid: str, sub: str) -> bool:
        now = time.monotonic()
        with self._lock:
            last = self._last_activity.get(sid)
            if last is not None and now - last < self.activity_throttle:
                return True
            self._last_activity[sid] = now
        data = self._call(self.cfg.session_activity_url, sid, sub)
        active = bool(data and data.get("active") is True)
        if not active:
            with self._lock:
                self._check_cache.pop(sid, None)
        return active


def session_cookie(cfg: SsoConfig, name: str = "session", path: str = "/archive") -> tuple[str, dict[str, Any]]:
    """(nama_cookie, options). Path disesuaikan ke /archive untuk Vercel / iframe Superapp."""
    if path == "/":
        prefixed = f"__Host-{name}" if cfg.production else name
    else:
        prefixed = f"__Secure-{cfg.service_id}_{name}" if cfg.production else f"{cfg.service_id}_{name}"
    return prefixed, {"httponly": True, "secure": cfg.production, "samesite": "lax", "path": path}


def security_headers(*, sensitive: bool = False, hsts: bool = True) -> dict[str, str]:
    h = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "SAMEORIGIN",
        "Referrer-Policy": "same-origin" if sensitive else "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        "Cross-Origin-Opener-Policy": "same-origin",
        "Content-Security-Policy": (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'self' https://mysuka.web.id; "
            "form-action 'self'"
        ),
    }
    if hsts:
        h["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    if sensitive:
        h["Cache-Control"] = "no-store"
    return h


def safe_next(value: str | None, fallback: str = "/archive/dashboard") -> str:
    if not value or not value.startswith("/") or value.startswith("//") or "\\" in value or any(ord(c) < 32 for c in value):
        return fallback
    return value