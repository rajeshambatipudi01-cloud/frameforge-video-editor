import mimetypes
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from app.config import settings
from app.database import connection

router = APIRouter(prefix="/projects/{project_id}/media", tags=["media"])
MAX_PROBE_SECONDS = 15

def detect_media_type(header: bytes) -> str | None:
    if header.startswith(b"\x89PNG\r\n\x1a\n"): return "image/png"
    if header.startswith(b"\xff\xd8\xff"): return "image/jpeg"
    if header.startswith((b"GIF87a", b"GIF89a")): return "image/gif"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP": return "image/webp"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WAVE": return "audio/wav"
    if header.startswith(b"ID3") or (len(header) >= 2 and header[0] == 0xFF and header[1] & 0xE0 == 0xE0): return "audio/mpeg"
    if header.startswith(b"OggS"): return "audio/ogg"
    if header.startswith(b"fLaC"): return "audio/flac"
    if len(header) >= 12 and header[4:8] == b"ftyp": return "video/mp4"
    if header.startswith(b"\x1a\x45\xdf\xa3"): return "video/webm"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"AVI ": return "video/x-msvideo"
    return None

def get_media_row(project_id: str, media_id: str):
    with connection() as db:
        row = db.execute("SELECT * FROM media WHERE project_id=? AND id=?", (project_id, media_id)).fetchone()
    if row is None:
        raise HTTPException(404, "Media not found")
    return row

def media_path(project_id: str, stored_name: str) -> Path:
    root = (settings.data_dir / "media" / project_id).resolve()
    target = (root / stored_name).resolve()
    if target.parent != root:
        raise HTTPException(400, "Invalid media path")
    if not target.is_file():
        raise HTTPException(404, "Media file not found")
    return target

@router.post("", status_code=status.HTTP_201_CREATED)
async def upload_media(project_id: str, file: UploadFile = File(...)):
    with connection() as db:
        exists = db.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone()
    if not exists:
        raise HTTPException(404, "Project not found")
    media_id = str(uuid4())
    folder = settings.data_dir / "media" / project_id
    folder.mkdir(parents=True, exist_ok=True)
    suffix = Path(file.filename or "upload").suffix.lower()[:12]
    stored_name = f"{media_id}{suffix}"
    destination = folder / stored_name
    total = 0
    header = b""
    try:
        with destination.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                if len(header) < 32:
                    header = (header + chunk)[:32]
                total += len(chunk)
                if total > settings.max_upload_mb * 1024 * 1024:
                    raise HTTPException(413, "Upload exceeds configured size limit")
                output.write(chunk)
        if total == 0:
            raise HTTPException(400, "Empty upload")
        detected = detect_media_type(header)
        if detected is None:
            raise HTTPException(415, "File content is not a supported image, audio or video format")
        supplied = (file.content_type or "application/octet-stream").lower().split(";")[0].strip()
        if supplied not in ("application/octet-stream", detected):
            compatible = {"audio/x-wav": "audio/wav", "audio/mp3": "audio/mpeg", "video/quicktime": "video/mp4"}
            if compatible.get(supplied) != detected:
                raise HTTPException(415, "Declared media type does not match file content")
        created = datetime.now(timezone.utc).isoformat()
        with connection() as db:
            db.execute("INSERT INTO media(id,project_id,filename,stored_name,mime_type,size_bytes,created_at) VALUES(?,?,?,?,?,?,?)", (media_id, project_id, Path(file.filename or "media").name, stored_name, detected, total, created))
        return {"id": media_id, "project_id": project_id, "filename": Path(file.filename or "media").name, "mime_type": detected, "size_bytes": total, "created_at": created}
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

@router.get("/{media_id}/content")
def stream_media(project_id: str, media_id: str):
    row = get_media_row(project_id, media_id)
    path = media_path(project_id, row["stored_name"])
    return FileResponse(path, media_type=row["mime_type"], filename=row["filename"], content_disposition_type="inline")

@router.get("/{media_id}/probe")
def probe_media(project_id: str, media_id: str):
    row = get_media_row(project_id, media_id)
    path = media_path(project_id, row["stored_name"])
    executable = shutil.which("ffprobe")
    if executable is None:
        raise HTTPException(503, "FFprobe is not installed on this server")
    try:
        result = subprocess.run([executable, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)], capture_output=True, text=True, timeout=MAX_PROBE_SECONDS, check=False)
    except subprocess.TimeoutExpired:
        raise HTTPException(504, "Media probing timed out")
    if result.returncode != 0:
        raise HTTPException(422, "FFprobe could not read this media file")
    import json
    try:
        metadata = json.loads(result.stdout)
    except json.JSONDecodeError:
        raise HTTPException(502, "FFprobe returned invalid metadata")
    return {"media_id": media_id, "format": metadata.get("format", {}), "streams": metadata.get("streams", [])}
