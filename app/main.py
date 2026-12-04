from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routers import auth

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Backend Box Archive (Isolated Auth Gateway for My-SUKA SSO v1.1.0)"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://mysuka.web.id", "http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Hanya meregistrasikan router autentikasi
app.include_router(auth.router)

@app.get("/", tags=["Health Check"])
async def root():
    return {
        "system": settings.PROJECT_NAME,
        "status": "online",
        "sso_client_id": settings.MYSUKA_CLIENT_ID
    }