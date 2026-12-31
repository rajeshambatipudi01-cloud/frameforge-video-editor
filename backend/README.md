# FrameForge API

FastAPI service for local-first project metadata, media ingestion, timeline state and background export jobs.

## Run

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn app.main:app --reload --app-dir backend
```

Set `FRAMEFORGE_DATA_DIR=./backend/data` from the repository root to keep the SQLite database and media under `backend/data`. The default is `./data` relative to the process working directory.

## API

- `GET /api/health`
- `POST /api/projects`, `GET /api/projects`, `GET /api/projects/{project_id}`
- `PATCH /api/projects/{project_id}`, `DELETE /api/projects/{project_id}`
- `POST /api/projects/{project_id}/media`, `GET /api/projects/{project_id}/media`
- `GET /api/projects/{project_id}/media/{media_id}/content`
- `GET /api/projects/{project_id}/media/{media_id}/probe` (requires FFprobe)
- `GET /api/projects/{project_id}/timeline`, `PUT /api/projects/{project_id}/timeline`
- `POST /api/projects/{project_id}/exports`
- `GET /api/projects/{project_id}/exports`, `GET /api/projects/{project_id}/exports/{job_id}`
- `GET /api/projects/{project_id}/exports/{job_id}/download`

## Timeline format

The timeline endpoint stores a versioned clip list in the project's JSON document. Each clip has a unique ID, a media ID belonging to the same project, a track ID, timeline start, source in-point, duration and volume. The current API validates and persists timeline state; it does not yet perform multi-track compositing or transitions.

## Export presets

- `social-1080p`: H.264/AAC, 1080p target, 30 fps.
- `professional-4k`: H.264/AAC, 2160p target, 30 fps. Requires suitable source media and hardware; upscaling does not create genuine 4K detail.
- `source-copy`: stream copy where the source codecs/container are compatible.

Export jobs are persisted and run as FastAPI background tasks. Install FFmpeg and ensure `ffmpeg` is on PATH. The current renderer exports one source media file per job; it does not yet render the saved multi-clip timeline. Job progress currently reports queued/running/completed or failed states, not granular FFmpeg percentage.

## Tests

```bash
pip install -r backend/requirements.txt
cd backend
python -m pytest -q
```

## Security and deployment status

This remains a local-development foundation. It does not yet include authentication, authorization, malware scanning, cloud sync, rate limiting, hardened multi-tenant isolation, a durable distributed job queue, or production deployment controls. File signature checks are a basic format gate, not malware detection or full media validation. Do not expose it publicly or upload sensitive material until those controls are implemented.