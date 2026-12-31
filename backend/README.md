# FrameForge API

FastAPI service for local-first project metadata and media ingestion.

## Run

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn app.main:app --reload --app-dir backend
```

Set `FRAMEFORGE_DATA_DIR=./backend/data` from the repository root to keep the SQLite database and media under `backend/data`. The default is `./data` relative to the process working directory.

## Endpoints

- `GET /api/health`
- `POST /api/projects`
- `GET /api/projects`
- `GET /api/projects/{project_id}`
- `PATCH /api/projects/{project_id}`
- `DELETE /api/projects/{project_id}` (also removes that project's media directory)
- `POST /api/projects/{project_id}/media` (streamed upload with file-signature validation and configured size limit)
- `GET /api/projects/{project_id}/media`
- `GET /api/projects/{project_id}/media/{media_id}/content` (inline media response)
- `GET /api/projects/{project_id}/media/{media_id}/probe` (FFprobe metadata; requires `ffprobe` on PATH)

## Tests

From the repository root:

```bash
pip install -r backend/requirements.txt
cd backend
python -m pytest -q
```

FFprobe is an optional system dependency. The probe endpoint returns HTTP 503 when it is not installed and a bounded timeout is used for probing.

## Security status

This remains a local-development foundation. It does not yet include authentication, authorization, malware scanning, cloud sync, rate limiting, hardened multi-tenant isolation, or production deployment controls. File signature checks are a basic format gate, not malware detection or full media validation. Do not expose it publicly or upload sensitive material until those controls are implemented.