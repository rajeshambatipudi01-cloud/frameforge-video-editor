from fastapi.testclient import TestClient
import app.database as database
import app.routers.media as media_router
from app.config import settings
from app.main import app

PNG = b"\x89PNG\r\n\x1a\n" + b"frameforge-test-image"

def client_for(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "frameforge.sqlite3")
    database.init_db()
    return TestClient(app)

def test_project_crud_and_missing_project(tmp_path, monkeypatch):
    with client_for(tmp_path, monkeypatch) as client:
        created = client.post("/api/projects", json={"name": "First cut", "project_json": {"version": 1}})
        assert created.status_code == 201
        project_id = created.json()["id"]
        assert client.get("/api/projects/" + project_id).json()["project"] == {"version": 1}
        updated = client.patch("/api/projects/" + project_id, json={"name": "Final cut"})
        assert updated.status_code == 200
        assert updated.json()["name"] == "Final cut"
        assert len(client.get("/api/projects").json()) == 1
        assert client.delete("/api/projects/" + project_id).status_code == 204
        assert client.get("/api/projects/" + project_id).status_code == 404

def test_upload_stream_and_delete_media_lifecycle(tmp_path, monkeypatch):
    with client_for(tmp_path, monkeypatch) as client:
        project = client.post("/api/projects", json={"name": "Media project"}).json()
        project_id = project["id"]
        upload = client.post("/api/projects/" + project_id + "/media", files={"file": ("sample.png", PNG, "image/png")})
        assert upload.status_code == 201
        media_id = upload.json()["id"]
        media_folder = tmp_path / "media" / project_id
        assert any(media_folder.iterdir())
        streamed = client.get("/api/projects/" + project_id + "/media/" + media_id + "/content")
        assert streamed.status_code == 200
        assert streamed.content == PNG
        assert streamed.headers["content-type"].startswith("image/png")
        assert client.delete("/api/projects/" + project_id).status_code == 204
        assert not media_folder.exists()

def test_upload_rejects_unsupported_or_mismatched_content(tmp_path, monkeypatch):
    with client_for(tmp_path, monkeypatch) as client:
        project = client.post("/api/projects", json={"name": "Media project"}).json()
        url = "/api/projects/" + project["id"] + "/media"
        unsupported = client.post(url, files={"file": ("notes.txt", b"not media", "text/plain")})
        assert unsupported.status_code == 415
        mismatch = client.post(url, files={"file": ("sample.png", PNG, "video/mp4")})
        assert mismatch.status_code == 415

def test_probe_returns_clear_error_when_ffprobe_missing(tmp_path, monkeypatch):
    with client_for(tmp_path, monkeypatch) as client:
        project = client.post("/api/projects", json={"name": "Probe project"}).json()
        upload = client.post("/api/projects/" + project["id"] + "/media", files={"file": ("sample.png", PNG, "image/png")})
        media_id = upload.json()["id"]
        monkeypatch.setattr(media_router.shutil, "which", lambda name: None)
        response = client.get("/api/projects/" + project["id"] + "/media/" + media_id + "/probe")
        assert response.status_code == 503
