# app/services/auth_sso.py

import os
import logging
from typing import Any, Dict, Optional, Tuple
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.config import settings
from app.database import supabase

from app.core.mysuka_sso import (
    SsoConfig,
    Verifier,
    SessionIndex,
    Claims,
    SsoError,
    new_login_transaction,
    verify_state,
    exchange_code,
)

logger = logging.getLogger("uvicorn.error")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/sso/mock-login")

try:
    sso_config = SsoConfig.from_env()
    verifier = Verifier(sso_config)
    session_index = SessionIndex()
except Exception as init_err:
    logger.warning(f"[SSO Config] Inisialisasi SsoConfig ditangguhkan/gagal: {init_err}")
    sso_config = None
    verifier = None
    session_index = SessionIndex()


def create_local_jwt_session(
    user_id: str,
    role: str,
    mysuka_user_id: Optional[str] = None,
    name: Optional[str] = None,
    auth_source: str = "mysuka",
    sid: Optional[str] = None,
) -> str:
    """
    Menerbitkan access token JWT lokal Box Archive (HS256).
    Menyimpan klaim sub, role, mysuka_user_id, name, auth_source, dan sid (Session ID).
    """
    expire_minutes = (
        getattr(settings, "JWT_ACCESS_TOKEN_EXPIRE_MINUTES", None)
        or getattr(settings, "ACCESS_TOKEN_EXPIRE_MINUTES", 480)
    )
    secret_key = (
        getattr(settings, "JWT_SECRET_KEY", None)
        or getattr(settings, "SECRET_KEY", "default_secret_key_change_me")
    )
    algorithm = (
        getattr(settings, "JWT_ALGORITHM", None)
        or getattr(settings, "ALGORITHM", "HS256")
    )

    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role.lower(),
        "auth_source": auth_source,
        "exp": now + timedelta(minutes=expire_minutes),
        "iat": now,
    }

    if mysuka_user_id:
        payload["mysuka_user_id"] = str(mysuka_user_id)
    if name:
        payload["name"] = name
        payload["nama"] = name
    if sid:
        payload["sid"] = str(sid)

    return jwt.encode(payload, secret_key, algorithm=algorithm)


async def verify_mysuka_token(token: str) -> Claims:
    """
    Memvalidasi Handoff JWT RS256 dari My-SUKA menggunakan Verifier mysuka_sso.
    Memeriksa kid, RS256, iss, aud, typ, sub UUID, exp (<= 60s), dan status active.
    """
    if not verifier:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Konfigurasi SSO My-SUKA belum dikonfigurasi pada server.",
        )

    try:
        claims = verifier.verify_handoff(token)
        return claims
    except SsoError as err:
        logger.warning(f"[SSO Verification] Gagal verifikasi handoff JWT: {err}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Token SSO tidak valid: {str(err)}",
        )
    except Exception as exc:
        logger.error(f"[SSO Verification] Error tidak terduga: {exc}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Verifikasi token SSO gagal.",
        )


def jit_provisioning_user(user_info: Any) -> Tuple[str, str]:
    """
    Just-In-Time (JIT) Provisioning Pengguna:
    1. Simpan/update payload mentah ke tabel sso_users di Supabase.
    2. Pencocokan NIM/NIP ke tabel master (mahasiswa/dosen) via id_mahasiswa / id_dosen.
    3. Tautkan UUID mysuka_user_id ke record master.
    4. Kembalikan tuple (internal_user_id, display_nama).
    """
    if isinstance(user_info, Claims):
        mysuka_sub = user_info.sub
        profile = user_info.profile
    elif isinstance(user_info, dict):
        mysuka_sub = str(user_info.get("sub", ""))
        profile = user_info.get("profile", user_info) if isinstance(user_info.get("profile"), dict) else user_info
    else:
        mysuka_sub = ""
        profile = {}

    identifier = str(
        profile.get("nim_nip")
        or profile.get("identifier")
        or profile.get("nim")
        or profile.get("nip")
        or ""
    )
    role = str(profile.get("role") or user_info.get("role", "mahasiswa")).lower()
    email = profile.get("email", "")
    nama_input = (
        profile.get("name")
        or profile.get("nama")
        or "Pengguna Box Archive"
    )

    try:
        supabase.table("sso_users").upsert(
            {
                "mysuka_sub": mysuka_sub,
                "identifier": identifier,
                "role": role,
                "email": email,
                "nama": nama_input,
                "last_login": datetime.now(timezone.utc).isoformat(),
            },
            on_conflict="mysuka_sub",
        ).execute()
    except Exception as err:
        logger.warning(f"[SSO Sync] Gagal mencatat snapshot ke sso_users: {err}")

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
        match_res = (
            supabase.table(target_table)
            .select(f"{pk_column}, {name_column}, mysuka_user_id")
            .eq(id_column, identifier)
            .execute()
        )

        if match_res.data and len(match_res.data) > 0:
            record = match_res.data[0]
            internal_user_id = str(record[pk_column])
            display_nama = record.get(name_column) or nama_input

            # Tautkan mysuka_user_id jika belum terhubung
            if not record.get("mysuka_user_id"):
                supabase.table(target_table).update(
                    {"mysuka_user_id": mysuka_sub}
                ).eq(pk_column, internal_user_id).execute()

            logger.info(
                f"[SSO Sync] User terhubung via {id_column} {identifier} -> DB ID ({pk_column}): {internal_user_id}"
            )
            return internal_user_id, display_nama

    except Exception as search_err:
        logger.warning(f"[SSO Sync] Gagal lookup {target_table}: {search_err}")

    try:
        new_payload = {
            name_column: nama_input,
            "email": email,
            "mysuka_user_id": mysuka_sub,
            id_column: identifier,
        }

        if role != "dosen":
            angkatan_extracted = (
                "20" + identifier[:2]
                if len(identifier) >= 2 and identifier[:2].isdigit()
                else str(datetime.now(timezone.utc).year)
            )
            new_payload["angkatan"] = angkatan_extracted

        insert_res = supabase.table(target_table).insert(new_payload).execute()
        new_record = insert_res.data[0]
        return str(new_record[pk_column]), nama_input
    except Exception as insert_err:
        logger.error(f"[SSO Sync] Gagal membuat user baru pada {target_table}: {insert_err}")
        return mysuka_sub, nama_input


async def get_current_user(token: str = Depends(oauth2_scheme)) -> Dict[str, Any]:
    """
    Mengambil payload JWT lokal Box Archive dari request terautentikasi.
    """
    secret_key = (
        getattr(settings, "JWT_SECRET_KEY", None)
        or getattr(settings, "SECRET_KEY", "default_secret_key_change_me")
    )
    algorithm = (
        getattr(settings, "JWT_ALGORITHM", None)
        or getattr(settings, "ALGORITHM", "HS256")
    )

    try:
        payload = jwt.decode(token, secret_key, algorithms=[algorithm])
        return payload
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesi lokal tidak valid atau telah kedaluwarsa.",
        )