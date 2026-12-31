import os
from pathlib import Path

class Settings:
    data_dir = Path(os.getenv("FRAMEFORGE_DATA_DIR", "./data")).resolve()
    max_upload_mb = int(os.getenv("FRAMEFORGE_MAX_UPLOAD_MB", "2048"))
    cors_origins = [x.strip() for x in os.getenv("FRAMEFORGE_CORS_ORIGINS", "http://localhost:5173").split(",") if x.strip()]

settings = Settings()
