from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.database import connection

router = APIRouter(prefix="/projects/{project_id}/timeline", tags=["timeline"])

class Clip(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    media_id: str = Field(min_length=1, max_length=80)
    track_id: str = Field(default="video-1", min_length=1, max_length=80)
    start: float = Field(ge=0)
    source_in: float = Field(default=0, ge=0)
    duration: float = Field(gt=0, le=86400)
    volume: float = Field(default=1, ge=0, le=2)

class TimelineUpdate(BaseModel):
    version: int = Field(default=1, ge=1)
    clips: list[Clip] = Field(default_factory=list, max_length=2000)

def project_row(project_id):
    with connection() as db:
        row = db.execute("SELECT project_json FROM projects WHERE id=?", (project_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Project not found")
    import json
    return json.loads(row["project_json"])

@router.get("")
def get_timeline(project_id: str):
    project = project_row(project_id)
    return project.get("timeline", {"version": 1, "clips": []})

@router.put("")
def save_timeline(project_id: str, payload: TimelineUpdate):
    project = project_row(project_id)
    clip_ids = [clip.id for clip in payload.clips]
    if len(clip_ids) != len(set(clip_ids)):
        raise HTTPException(422, "Clip IDs must be unique")
    media_ids = {clip.media_id for clip in payload.clips}
    if media_ids:
        placeholders = ",".join("?" for _ in media_ids)
        with connection() as db:
            rows = db.execute("SELECT id FROM media WHERE project_id=? AND id IN (" + placeholders + ")", [project_id, *media_ids]).fetchall()
        if {row["id"] for row in rows} != media_ids:
            raise HTTPException(422, "Every clip must reference media in this project")
    project["timeline"] = payload.model_dump()
    import json
    timestamp = datetime.now(timezone.utc).isoformat()
    with connection() as db:
        db.execute("UPDATE projects SET project_json=?, updated_at=? WHERE id=?", (json.dumps(project), timestamp, project_id))
    return project["timeline"]
