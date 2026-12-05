from typing import Optional
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "Box Archive Auth Service"
    VERSION: str = "1.0.0"

    SUPABASE_URL: str
    SUPABASE_KEY: str
    SUPABASE_SERVICE_ROLE_KEY: Optional[str] = None

    GROQ_API_KEY: Optional[str] = None
    
    # My-SUKA SSO Central Config
    MYSUKA_ISSUER: str = "https://mysuka.web.id"
    MYSUKA_CLIENT_ID: str = "archive"
    MYSUKA_CLIENT_SECRET: str = "secret-unik-archive"
    MYSUKA_CALLBACK_URL: str = "https://mysuka.web.id/archive/sso-callback"
    MYSUKA_JWKS_URL: str = "https://mysuka.web.id/.well-known/jwks.json"
    MYSUKA_DASHBOARD_URL: str = "https://mysuka.web.id/archive/dashboard"
    MYSUKA_EXCHANGE_URL: str = "https://mysuka.web.id/api/sso/exchange"

    JWT_SECRET_KEY: str = "box-archive-local-jwt-secret-key-32bits"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()