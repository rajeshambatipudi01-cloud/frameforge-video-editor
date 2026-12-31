from fastapi import APIRouter
from datetime import datetime, timezone

router = APIRouter(tags=["system"])

@router.get("/health")
def health():
    return {"status": "ok", "service": "frameforge-api", "timestamp": datetime.now(timezone.utc).isoformat()}
