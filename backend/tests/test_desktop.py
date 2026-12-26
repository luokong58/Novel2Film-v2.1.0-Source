from fastapi.testclient import TestClient
from app.desktop import create_desktop
import pytest
from starlette import responses

def test_single_port_static_and_api(tmp_path):
    dist=tmp_path/"dist";(dist/"assets").mkdir(parents=True)
    (dist/"index.html").write_text("<html>Novel2Film</html>")
    (dist/"logo.svg").write_text("<svg/>")
    (dist/"assets"/"index.js").write_text("console.log('test')")
    with TestClient(create_desktop(tmp_path/"test.db",dist),base_url="http://127.0.0.1:8765") as client:
        assert client.get("/").status_code==200
        assert client.get("/projects/any").text=="<html>Novel2Film</html>"
        assert client.get("/assets/index.js").status_code==200
        assert client.get("/logo.svg").status_code==200
        assert client.get("/api/health").json()["status"]=="ok"
        assert client.get("/api/does-not-exist").status_code==404
        assert client.get("/.env").status_code==404
        assert client.get("/",headers={"Host":"evil.invalid"}).status_code==400
        assert client.post("/api/projects",headers={"Origin":"https://evil.invalid"},json={"name":"拒绝"}).status_code==403
        assert client.post("/api/projects",headers={"Origin":"http://127.0.0.1:8765"},json={"name":"允许"}).status_code==201
        assert len(client.get("/api/projects").json())==1

@pytest.mark.parametrize("extension", [".js", ".mjs"])
def test_javascript_assets_ignore_os_mime_mapping(tmp_path, monkeypatch, extension):
    dist = tmp_path / "dist"
    assets = dist / "assets"
    assets.mkdir(parents=True)
    filename = "index" + extension
    (dist / "index.html").write_text(f'<script type="module" src="/assets/{filename}"></script>')
    (assets / filename).write_text("console.log('test')")
    monkeypatch.setattr(responses, "guess_type", lambda path: ("text/plain", None))

    with TestClient(create_desktop(tmp_path / "test.db", dist), base_url="http://127.0.0.1") as client:
        url = "/assets/" + filename
        response = client.get(url)
        assert response.status_code == 200
        assert response.headers["content-type"] == "text/javascript; charset=utf-8"
        assert response.text == "console.log('test')"
        assert client.head(url).headers["content-type"] == response.headers["content-type"]
        assert client.get(url, headers={"If-None-Match": response.headers["etag"]}).status_code == 304


def test_missing_build(tmp_path):
    with pytest.raises(RuntimeError):
        create_desktop(tmp_path/"test.db",tmp_path/"none")
