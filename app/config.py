import os
from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    PROJECT_NAME: str = "Box Archive Auth Service"
    VERSION: str = "1.0.0"

    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "https://hnwupyramsxrtpmdqhqw.supabase.co")
    SUPABASE_KEY: str = os.getenv("SUPABASE_KEY", "sb_publishable_HRk5B1BNwVgD_uk6IXVW7g_1MCQhInT")
    SUPABASE_SERVICE_ROLE_KEY: Optional[str] = None

    GROQ_API_KEY = os.getenv("GROQ_API_KEY", None)
    
    # My-SUKA SSO Central Config
    MYSUKA_ISSUER: str = os.getenv("MYSUKA_ISSUER", "https://mysuka.web.id")
    MYSUKA_CLIENT_ID: str = os.getenv("MYSUKA_CLIENT_ID", "archive")
    MYSUKA_CLIENT_SECRET: str = os.getenv("MYSUKA_CLIENT_SECRET", "secret-unik-archive")
    MYSUKA_CALLBACK_URL: str = os.getenv("MYSUKA_CALLBACK_URL", "https://mysuka.web.id/archive/sso-callback")
    MYSUKA_JWKS_URL: str = os.getenv("MYSUKA_JWKS_URL", "https://mysuka.web.id/.well-known/jwks.json")
    MYSUKA_DASHBOARD_URL: str = os.getenv("MYSUKA_DASHBOARD_URL", "https://mysuka.web.id/archive/dashboard")
    MYSUKA_EXCHANGE_URL: str = os.getenv("MYSUKA_EXCHANGE_URL", "https://mysuka.web.id/api/sso/exchange")

    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "box-archive-local-jwt-secret-key-32bits")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    class Settings(BaseSettings):
        SUPABASE_URL: str
        SUPABASE_KEY: str
        SUPABASE_SERVICE_ROLE_KEY: Optional[str] = None
        JWT_SECRET_KEY: str = "supersecretkey123"
        JWT_ALGORITHM: str = "HS256"

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()