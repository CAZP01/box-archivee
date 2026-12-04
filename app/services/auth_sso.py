import base64
import hashlib
import os
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import jwt
from jwt import PyJWKClient
from fastapi import HTTPException, status, Depends
from fastapi.security import OAuth2PasswordBearer
from app.config import settings
from app.database import supabase

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
jwks_client = PyJWKClient(settings.MYSUKA_JWKS_URL)

# Memory store sementara untuk state & verifier PKCE S256
pkce_store: Dict[str, str] = {}
used_jti_store: set = set()

def generate_pkce_pair() -> tuple[str, str]:
    """Membuat code_verifier dan code_challenge (S256)[cite: 2, 4]."""
    verifier = base64.urlsafe_b64encode(os.urandom(32)).decode('utf-8').rstrip('=')
    challenge_bytes = hashlib.sha256(verifier.encode('utf-8')).digest()
    challenge = base64.urlsafe_b64encode(challenge_bytes).decode('utf-8').rstrip('=')
    return verifier, challenge

def create_local_jwt_session(user_id: str, role: str, mysuka_user_id: str = None) -> str:
    expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode = {
        "sub": str(user_id),
        "role": role,
        "exp": expire
    }
    if mysuka_user_id:
        to_encode["mysuka_user_id"] = mysuka_user_id
        
    encoded_jwt = jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt

async def verify_mysuka_token(token: str) -> Dict[str, Any]:
    """Memvalidasi Handoff JWT RS256 dari My-SUKA[cite: 2, 4]."""
    try:
        signing_key = jwks_client.get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=settings.MYSUKA_CLIENT_ID,
            issuer=settings.MYSUKA_ISSUER
        )

        if payload.get("typ") != "mysuka_sso" or payload.get("service_id") != "archive":
            raise HTTPException(status_code=400, detail="Claims token SSO invalid[cite: 4]")
            
        jti = payload.get("jti")
        if jti in used_jti_store:
            raise HTTPException(status_code=400, detail="Token replay detected[cite: 4]")
        used_jti_store.add(jti)

        profile = payload.get("profile", {})
        if profile.get("status") != "active":
            raise HTTPException(status_code=403, detail="Akun My-SUKA tidak aktif[cite: 4]")

        return payload
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Token SSO tidak valid: {str(e)}")

async def jit_provisioning_user(profile: Dict[str, Any], sub_uuid: str) -> Dict[str, Any]:
    """
    Eksekusi JIT Mapping ke tabel public.mahasiswa atau public.dosen[cite: 2, 4].
    """
    role = profile.get("role", "MAHASISWA").lower()
    
    if "dosen" in role:
        # 1. Cek atau simpan ke tabel public.dosen
        res = supabase.table("dosen").select("*").eq("mysuka_user_id", sub_uuid).execute()
        if res.data:
            return {"id": res.data[0]["id_dosen"], "role": "dosen"}

        new_dosen = {
            "mysuka_user_id": sub_uuid,
            "nidn": profile.get("nim_nip"),
            "nama_dosen": profile.get("name", "Dosen My-SUKA"),
            "email": profile.get("email"),
            "auth_source": "mysuka"
        }
        ins = supabase.table("dosen").insert(new_dosen).execute()
        return {"id": ins.data[0]["id_dosen"], "role": "dosen"}
    else:
        # 2. Cek atau simpan ke tabel public.mahasiswa
        res = supabase.table("mahasiswa").select("*").eq("mysuka_user_id", sub_uuid).execute()
        if res.data:
            return {"id": res.data[0]["id_mahasiswa"], "role": "mahasiswa"}

        new_mahasiswa = {
            "mysuka_user_id": sub_uuid,
            "nim": profile.get("nim_nip", f"NIM-{os.urandom(4).hex()}"),
            "nama_mahasiswa": profile.get("name", "Mahasiswa My-SUKA"),
            "prodi": profile.get("department", "Informatika"),
            "angkatan": datetime.now().year,
            "status": "Aktif",
            "email": profile.get("email"),
            "auth_source": "mysuka"
        }
        ins = supabase.table("mahasiswa").insert(new_mahasiswa).execute()
        return {"id": ins.data[0]["id_mahasiswa"], "role": "mahasiswa"}

async def get_current_user(token: str = Depends(oauth2_scheme)) -> Dict[str, Any]:
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except Exception:
        raise HTTPException(status_code=401, detail="Sesi lokal tidak valid atau kadaluwarsa[cite: 4]")