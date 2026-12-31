import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, HTTPException, status
from app.config import settings
from app.database import connection
from app.schemas import ProjectCreate, ProjectUpdate

router = APIRouter(prefix="/projects", tags=["projects"])

def now() -> str:
    return datetime.now(timezone.utc).isoformat()

def serialize(row):
    return {"id": row["id"], "name": row["name"], "project": json.loads(row["project_json"]), "created_at": row["created_at"], "updated_at": row["updated_at"]}

@router.post("", status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate):
    project_id, timestamp = str(uuid4()), now()
    with connection() as db:
        db.execute("INSERT INTO projects(id,name,project_json,created_at,updated_at) VALUES(?,?,?,?,?)", (project_id, payload.name, json.dumps(payload.project_json), timestamp, timestamp))
        row = db.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    return serialize(row)

@router.get("")
def list_projects():
    with connection() as db:
        rows = db.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
    return [serialize(row) for row in rows]

@router.get("/{project_id}")
def get_project(project_id: str):
    with connection() as db:
        row = db.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Project not found")
    return serialize(row)

@router.patch("/{project_id}")
def update_project(project_id: str, payload: ProjectUpdate):
    changes, values = [], []
    if payload.name is not None:
        changes.append("name=?"); values.append(payload.name)
    if payload.project_json is not None:
        changes.append("project_json=?"); values.append(json.dumps(payload.project_json))
    if not changes:
        raise HTTPException(400, "No changes supplied")
    changes.append("updated_at=?"); values.append(now()); values.append(project_id)
    with connection() as db:
        cursor = db.execute(f"UPDATE projects SET {', '.join(changes)} WHERE id=?", values)
        row = db.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    if cursor.rowcount == 0:
        raise HTTPException(404, "Project not found")
    return serialize(row)

@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str):
    with connection() as db:
        cursor = db.execute("DELETE FROM projects WHERE id=?", (project_id,))
    if cursor.rowcount == 0:
        raise HTTPException(404, "Project not found")
    media_root = (settings.data_dir / "media").resolve()
    project_media = (media_root / project_id).resolve()
    if project_media.parent == media_root and project_media.exists():
        shutil.rmtree(project_media)
