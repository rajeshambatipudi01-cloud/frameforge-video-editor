# FrameForge API

FastAPI service for local-first project metadata and media ingestion.

## Run

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --app-dir backend
```

The default SQLite database and uploaded media are stored under `backend/data` when started from the repository root with `FRAMEFORGE_DATA_DIR=./backend/data`.

## Endpoints

- `GET /api/health`
- `POST /api/projects`
- `GET /api/projects`
- `GET /api/projects/{project_id}`
- `PATCH /api/projects/{project_id}`
- `DELETE /api/projects/{project_id}`
- `POST /api/projects/{project_id}/media`
- `GET /api/projects/{project_id}/media`

This initial API is intended for local development. It does not yet include authentication, authorization, cloud sync, media download/streaming, malware scanning, or production deployment controls. Do not expose it publicly or upload sensitive material until those controls are implemented.
