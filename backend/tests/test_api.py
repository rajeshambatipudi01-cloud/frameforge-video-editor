from fastapi.testclient import TestClient
import app.database as database
from app.config import settings
from app.main import app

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

def test_deleting_project_removes_uploaded_media(tmp_path, monkeypatch):
    with client_for(tmp_path, monkeypatch) as client:
        project = client.post("/api/projects", json={"name": "Media project"}).json()
        project_id = project["id"]
        upload = client.post(
            "/api/projects/" + project_id + "/media",
            files={"file": ("sample.png", b"fake-image-data", "image/png")},
        )
        assert upload.status_code == 201
        media_folder = tmp_path / "media" / project_id
        assert any(media_folder.iterdir())
        assert client.delete("/api/projects/" + project_id).status_code == 204
        assert not media_folder.exists()

def test_media_upload_rejects_unsupported_type(tmp_path, monkeypatch):
    with client_for(tmp_path, monkeypatch) as client:
        project = client.post("/api/projects", json={"name": "Media project"}).json()
        response = client.post(
            "/api/projects/" + project["id"] + "/media",
            files={"file": ("notes.txt", b"not media", "text/plain")},
        )
        assert response.status_code == 415
