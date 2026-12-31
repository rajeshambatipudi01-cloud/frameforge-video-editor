from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import init_db
from app.routers import health, projects, media

app = FastAPI(title="FrameForge API", version="0.1.0", description="Local-first video editor application API")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True, allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["*"])

@app.on_event("startup")
def startup() -> None:
    init_db()

app.include_router(health.router, prefix="/api")
app.include_router(projects.router, prefix="/api")
app.include_router(media.router, prefix="/api")
