from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database import init_db
from app.routers import health, projects, media, timeline, exports

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="FrameForge API", version="0.2.0", description="Local-first video editor application API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["*"])

app.include_router(health.router, prefix="/api")
app.include_router(projects.router, prefix="/api")
app.include_router(media.router, prefix="/api")
app.include_router(timeline.router, prefix="/api")
app.include_router(exports.router, prefix="/api")
