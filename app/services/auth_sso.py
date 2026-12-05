import base64
import hashlib
import os
from typing import Any, Dict, Optional, Tuple
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt import PyJWKClient
from app.config import settings
import logging
from datetime import datetime, timedelta, timezone
from supabase import create_client
from typing import Tuple

logger = logging.getLogger("uvicorn.error")

supabase = create_client(settings.SUPABASE_URL, settings.SUPABASE_KEY)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
jwks_client = PyJWKClient(settings.MYSUKA_JWKS_URL)

pkce_store: Dict[str, str] = {}
used_jti_store: set = set()


def generate_pkce_pair() -> Tuple[str, str]:
    """Membuat code_verifier dan code_challenge (S256)."""
    verifier = base64.urlsafe_b64encode(os.urandom(32)).decode("utf-8").rstrip("=")
    challenge_bytes = hashlib.sha256(verifier.encode("utf-8")).digest()
    challenge = base64.urlsafe_b64encode(challenge_bytes).decode("utf-8").rstrip("=")
    return verifier, challenge

def create_local_jwt_session(user_id: str, role: str, mysuka_user_id: Optional[str] = None) -> str:
    """Menerbitkan access token JWT lokal Box Archive."""
    expire_minutes = getattr(settings, "JWT_ACCESS_TOKEN_EXPIRE_MINUTES", None) or getattr(settings, "ACCESS_TOKEN_EXPIRE_MINUTES", 60)
    secret_key = getattr(settings, "JWT_SECRET_KEY", None) or getattr(settings, "SECRET_KEY", "default_secret_key_change_me")
    algorithm = getattr(settings, "JWT_ALGORITHM", None) or getattr(settings, "ALGORITHM", "HS256")

    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role.lower(),
        "exp": now + timedelta(minutes=expire_minutes),
        "iat": now,
    }
    if mysuka_user_id:
        payload["mysuka_user_id"] = str(mysuka_user_id)

    return jwt.encode(payload, secret_key, algorithm=algorithm)

async def verify_mysuka_token(token: str) -> Dict[str, Any]:
    """Memvalidasi Handoff JWT RS256 dari My-SUKA."""
    try:
        signing_key = jwks_client.get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.MYSUKA_CLIENT_ID,
            issuer=settings.MYSUKA_ISSUER,
        )

        if payload.get("typ") != "mysuka_sso" or payload.get("service_id") != "archive":
            raise HTTPException(status_code=400, detail="Claims token SSO invalid")

        jti = payload.get("jti")
        if jti in used_jti_store:
            raise HTTPException(status_code=400, detail="Token replay detected")
        used_jti_store.add(jti)

        profile = payload.get("profile", {})
        if profile.get("status") != "active":
            raise HTTPException(status_code=403, detail="Akun My-SUKA tidak aktif")

        return payload
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Token SSO tidak valid: {str(e)}")

def jit_provisioning_user(user_info: dict) -> Tuple[str, str]:
    """
    1. Simpan/update payload mentah ke tabel sso_users.
    2. Cocokkan identifier (NIM/NIP) ke tabel master (mahasiswa/dosen) menggunakan id_mahasiswa / id_dosen.
    3. Kembalikan tuple (internal_user_id, display_nama).
    """
    mysuka_sub = str(user_info.get("sub", ""))
    identifier = str(
        user_info.get("identifier") or 
        user_info.get("nim") or 
        user_info.get("nip") or ""
    )
    role = str(user_info.get("role", "mahasiswa")).lower()
    email = user_info.get("email", "")
    nama_input = user_info.get("name") or user_info.get("nama") or "Pengguna Box Archive"

    try:
        supabase.table("sso_users").upsert({
            "mysuka_sub": mysuka_sub,
            "identifier": identifier,
            "role": role,
            "email": email,
            "nama": nama_input,
            "last_login": datetime.now(timezone.utc).isoformat()
        }, on_conflict="mysuka_sub").execute()
    except Exception as err:
        logger.warning(f"[SSO Sync] Gagal mencatat ke sso_users: {err}")

    if role == "dosen":
        target_table = "dosen"
        id_column = "nidn"
        pk_column = "id_dosen"
        name_column = "nama_dosen"
    else:
        target_table = "mahasiswa"
        id_column = "nim"
        pk_column = "id_mahasiswa"
        name_column = "nama_mahasiswa"

    try:
        match_res = supabase.table(target_table)\
            .select(f"{pk_column}, {name_column}, mysuka_user_id")\
            .eq(id_column, identifier)\
            .execute()

        if match_res.data and len(match_res.data) > 0:
            record = match_res.data[0]
            internal_user_id = str(record[pk_column])
            display_nama = record.get(name_column) or nama_input

            if not record.get("mysuka_user_id"):
                supabase.table(target_table)\
                    .update({"mysuka_user_id": mysuka_sub})\
                    .eq(pk_column, internal_user_id)\
                    .execute()

            logger.info(f"[SSO Sync] User terhubung via {id_column} {identifier} -> DB ID ({pk_column}): {internal_user_id}")
            return internal_user_id, display_nama

    except Exception as search_err:
        logger.warning(f"[SSO Sync] Gagal lookup {target_table}: {search_err}")

    try:
        new_payload = {
            name_column: nama_input,
            "email": email,
            "mysuka_user_id": mysuka_sub,
            id_column: identifier
        }

        if role != "dosen":
            angkatan_extracted = "20" + identifier[:2] if len(identifier) >= 2 and identifier[:2].isdigit() else str(datetime.now(timezone.utc).year)
            new_payload["angkatan"] = angkatan_extracted

        insert_res = supabase.table(target_table).insert(new_payload).execute()
        new_record = insert_res.data[0]
        return str(new_record[pk_column]), nama_input
    except Exception as insert_err:
        logger.error(f"[SSO Sync] Gagal membuat user baru: {insert_err}")
        return mysuka_sub, nama_input

async def get_current_user(token: str = Depends(oauth2_scheme)) -> Dict[str, Any]:
    """Mengambil payload JWT lokal pengguna terautentikasi."""
    secret_key = getattr(settings, "JWT_SECRET_KEY", None) or getattr(settings, "SECRET_KEY", "default_secret_key_change_me")
    algorithm = getattr(settings, "JWT_ALGORITHM", None) or getattr(settings, "ALGORITHM", "HS256")

    try:
        payload = jwt.decode(token, secret_key, algorithms=[algorithm])
        return payload
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesi lokal tidak valid atau kadaluwarsa")