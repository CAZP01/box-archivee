from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routers import auth, courses, archives, meetings

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Backend Box Archive (Isolated Auth Gateway for My-SUKA SSO v1.1.0)"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(courses.router)
app.include_router(archives.router)
app.include_router(meetings.router)

@app.get("/", tags=["Health Check"])
async def root():
    return {
        "system": settings.PROJECT_NAME,
        "status": "online",
        "sso_client_id": settings.MYSUKA_CLIENT_ID
    }