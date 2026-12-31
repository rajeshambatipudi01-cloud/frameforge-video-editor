import mimetypes
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, File, HTTPException, UploadFile, status
from app.config import settings
from app.database import connection

router = APIRouter(prefix="/projects/{project_id}/media", tags=["media"])
ALLOWED_PREFIXES = ("video/", "audio/", "image/")

@router.post("", status_code=status.HTTP_201_CREATED)
async def upload_media(project_id: str, file: UploadFile = File(...)):
    mime = file.content_type or mimetypes.guess_type(file.filename or "")[0] or "application/octet-stream"
    if not mime.startswith(ALLOWED_PREFIXES):
        raise HTTPException(415, "Only video, audio and image media are supported")
    with connection() as db:
        exists = db.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone()
    if not exists:
        raise HTTPException(404, "Project not found")
    media_id = str(uuid4())
    folder = settings.data_dir / "media" / project_id
    folder.mkdir(parents=True, exist_ok=True)
    stored_name = f"{media_id}{Path(file.filename or 'upload').suffix[:16]}"
    destination = folder / stored_name
    total = 0
    try:
        with destination.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                total += len(chunk)
                if total > settings.max_upload_mb * 1024 * 1024:
                    raise HTTPException(413, "Upload exceeds configured size limit")
                output.write(chunk)
        if total == 0:
            raise HTTPException(400, "Empty upload")
        created = datetime.now(timezone.utc).isoformat()
        with connection() as db:
            db.execute("INSERT INTO media(id,project_id,filename,stored_name,mime_type,size_bytes,created_at) VALUES(?,?,?,?,?,?,?)", (media_id, project_id, Path(file.filename or 'media').name, stored_name, mime, total, created))
        return {"id": media_id, "project_id": project_id, "filename": Path(file.filename or 'media').name, "mime_type": mime, "size_bytes": total, "created_at": created}
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

@router.get("")
def list_media(project_id: str):
    with connection() as db:
        exists = db.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone()
        if not exists:
            raise HTTPException(404, "Project not found")
        rows = db.execute("SELECT id,filename,mime_type,size_bytes,created_at FROM media WHERE project_id=? ORDER BY created_at DESC", (project_id,)).fetchall()
    return [dict(row) for row in rows]
