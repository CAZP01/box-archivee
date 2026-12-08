from pydantic import BaseModel, EmailStr
from typing import Optional

class SSOLaunchResponse(BaseModel):
    launch_url: str
    state: str

class SSOCodeExchangeRequest(BaseModel):
    code: str
    code_verifier: str
    state: Optional[str] = None

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    mysuka_user_id: str
    user_name: str
    auth_source: str
    dashboard_redirect: str

class LocalLoginRequest(BaseModel):
    email: EmailStr
    password: str

class BackChannelLogoutPayload(BaseModel):
    logout_token: Optional[str] = None
    iss: Optional[str] = None
    aud: Optional[str] = None
    sub: Optional[str] = None
    sid: Optional[str] = None
    jti: Optional[str] = None
    typ: Optional[str] = None