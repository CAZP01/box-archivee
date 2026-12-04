from pydantic import BaseModel, EmailStr
from typing import Optional

class SSOLaunchResponse(BaseModel):
    launch_url: str
    state: str

class SSOCodeExchangeRequest(BaseModel):
    code: str
    state: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    auth_source: str
    dashboard_redirect: str

class LocalLoginRequest(BaseModel):
    email: EmailStr
    password: str

class BackChannelLogoutPayload(BaseModel):
    iss: str
    aud: str
    sub: str
    jti: str
    typ: str