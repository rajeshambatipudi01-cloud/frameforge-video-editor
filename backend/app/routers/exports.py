import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from app.config import settings
from app.database import connection

router = APIRouter(prefix="/projects/{project_id}/exports", tags=["exports"])
PRESETS = {
    "social-1080p": ["-vf", "scale=-2:1080", "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "192k"],
    "professional-4k": ["-vf", "scale=-2:2160", "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-c:a", "aac", "-b:a", "320k"],
    "source-copy": ["-c", "copy"],
}

class ExportCreate(BaseModel):
    media_id: str = Field(min_length=1, max_length=80)
    preset: str = Field(default="social-1080p", pattern="^(social-1080p|professional-4k|source-copy)$")

def update_job(job_id, state, progress, error=None):
    timestamp = datetime.now(timezone.utc).isoformat()
    with connection() as db:
        db.execute("UPDATE export_jobs SET status=?, progress=?, error=?, updated_at=? WHERE id=?", (state, progress, error, timestamp, job_id))

def run_export(job_id, project_id, media_id, preset, output_path):
    with connection() as db:
        row = db.execute("SELECT stored_name FROM media WHERE id=? AND project_id=?", (media_id, project_id)).fetchone()
    if row is None:
        update_job(job_id, "failed", 0, "Source media not found")
        return
    source_root = (settings.data_dir / "media" / project_id).resolve()
    source = (source_root / row["stored_name"]).resolve()
    if source.parent != source_root or not source.is_file():
        update_job(job_id, "failed", 0, "Source media file is unavailable")
        return
    executable = shutil.which("ffmpeg")
    if executable is None:
        update_job(job_id, "failed", 0, "FFmpeg is not installed on this server")
        return
    update_job(job_id, "running", 5)
    command = [executable, "-y", "-i", str(source), *PRESETS[preset], str(output_path)]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=7200, check=False)
        if result.returncode != 0 or not output_path.is_file() or output_path.stat().st_size == 0:
            output_path.unlink(missing_ok=True)
            update_job(job_id, "failed", 0, result.stderr[-2000:] or "FFmpeg export failed")
            return
        update_job(job_id, "completed", 100)
    except subprocess.TimeoutExpired:
        output_path.unlink(missing_ok=True)
        update_job(job_id, "failed", 0, "Export exceeded the two-hour time limit")

@router.post("", status_code=status.HTTP_202_ACCEPTED)
def create_export(project_id: str, payload: ExportCreate, tasks: BackgroundTasks):
    with connection() as db:
        project = db.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone()
        media = db.execute("SELECT 1 FROM media WHERE id=? AND project_id=?", (payload.media_id, project_id)).fetchone()
    if project is None:
        raise HTTPException(404, "Project not found")
    if media is None:
        raise HTTPException(404, "Media not found in this project")
    job_id = str(uuid4())
    output_name = job_id + ".mp4"
    output_dir = settings.data_dir / "exports" / project_id
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / output_name
    timestamp = datetime.now(timezone.utc).isoformat()
    with connection() as db:
        db.execute("INSERT INTO export_jobs(id,project_id,media_id,status,progress,preset,output_name,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)", (job_id, project_id, payload.media_id, "queued", 0, payload.preset, output_name, timestamp, timestamp))
    tasks.add_task(run_export, job_id, project_id, payload.media_id, payload.preset, output_path)
    return {"id": job_id, "status": "queued", "progress": 0, "preset": payload.preset}

@router.get("")
def list_exports(project_id: str):
    with connection() as db:
        if db.execute("SELECT 1 FROM projects WHERE id=?", (project_id,)).fetchone() is None:
            raise HTTPException(404, "Project not found")
        rows = db.execute("SELECT id,status,progress,preset,error,created_at,updated_at FROM export_jobs WHERE project_id=? ORDER BY created_at DESC", (project_id,)).fetchall()
    return [dict(row) for row in rows]

@router.get("/{job_id}")
def get_export(project_id: str, job_id: str):
    with connection() as db:
        row = db.execute("SELECT * FROM export_jobs WHERE id=? AND project_id=?", (job_id, project_id)).fetchone()
    if row is None:
        raise HTTPException(404, "Export job not found")
    return {"id": row["id"], "status": row["status"], "progress": row["progress"], "preset": row["preset"], "error": row["error"], "created_at": row["created_at"], "updated_at": row["updated_at"]}

@router.get("/{job_id}/download")
def download_export(project_id: str, job_id: str):
    with connection() as db:
        row = db.execute("SELECT status,output_name FROM export_jobs WHERE id=? AND project_id=?", (job_id, project_id)).fetchone()
    if row is None:
        raise HTTPException(404, "Export job not found")
    if row["status"] != "completed":
        raise HTTPException(409, "Export is not complete")
    root = (settings.data_dir / "exports" / project_id).resolve()
    path = (root / row["output_name"]).resolve()
    if path.parent != root or not path.is_file():
        raise HTTPException(404, "Export file not found")
    return FileResponse(path, media_type="video/mp4", filename="frameforge-export.mp4")
