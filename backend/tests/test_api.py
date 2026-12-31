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

def test_timeline_save_validates_project_media(tmp_path, monkeypatch):
    with client_for(tmp_path, monkeypatch) as client:
        project = client.post("/api/projects", json={"name": "Timeline project"}).json()
        project_id = project["id"]
        upload = client.post("/api/projects/" + project_id + "/media", files={"file": ("sample.png", PNG, "image/png")})
        media_id = upload.json()["id"]
        url = "/api/projects/" + project_id + "/timeline"
        saved = client.put(url, json={"version": 1, "clips": [{"id": "clip-1", "media_id": media_id, "track_id": "video-1", "start": 0, "source_in": 0, "duration": 5}]})
        assert saved.status_code == 200
        assert saved.json()["clips"][0]["id"] == "clip-1"
        assert client.get(url).json()["clips"][0]["media_id"] == media_id
        invalid = client.put(url, json={"clips": [{"id": "bad", "media_id": "not-owned", "start": 0, "duration": 2}]})
        assert invalid.status_code == 422

def test_export_job_reports_missing_ffmpeg(tmp_path, monkeypatch):
    import app.routers.exports as export_router
    with client_for(tmp_path, monkeypatch) as client:
        project = client.post("/api/projects", json={"name": "Export project"}).json()
        project_id = project["id"]
        upload = client.post("/api/projects/" + project_id + "/media", files={"file": ("sample.png", PNG, "image/png")})
        media_id = upload.json()["id"]
        monkeypatch.setattr(export_router.shutil, "which", lambda name: None)
        response = client.post("/api/projects/" + project_id + "/exports", json={"media_id": media_id, "preset": "social-1080p"})
        assert response.status_code == 202
        job_id = response.json()["id"]
        job = client.get("/api/projects/" + project_id + "/exports/" + job_id)
        assert job.status_code == 200
        assert job.json()["status"] == "failed"
        assert "not installed" in job.json()["error"]
