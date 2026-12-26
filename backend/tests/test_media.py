import hashlib
import subprocess
from pathlib import Path
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.services.media_codec import tools_ready

pytestmark = pytest.mark.skipif(not tools_ready(), reason="FFmpeg and ffprobe needed")


@pytest.fixture
def fixture(tmp_path):
    image = tmp_path/"reference.png"
    video = tmp_path/"clip.mp4"
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=64x64",
                    "-frames:v","1","-threads","1",str(image)],check=True)
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=s=64x64:r=24",
                    "-t","1","-threads","1","-c:v","libx264","-pix_fmt","yuv420p",str(video)],check=True)
    return image.read_bytes(), video.read_bytes()


def project(c):
    return c.post("/api/projects",json={"name":"素材测试"}).json()["id"]


def url(pid):
    return f"/api/projects/{pid}/media"


def headers(pid, kind="character"):
    return {"X-Project-ID":pid,"X-Media-Kind":kind,"X-Media-Title":"Reference"}


def upload(c, pid, data, kind="character"):
    r=c.post(url(pid), headers=headers(pid,kind), content=data)
    assert r.status_code==201,r.text[:200]
    return r.json()


def test_media_persistence_and_scope(tmp_path,fixture):
    db=tmp_path/"data.db"
    with TestClient(create_app(db)) as c:
        p,other=project(c),project(c)
        a=upload(c,p,fixture[0])
        b=upload(c,p,fixture[1],"clip")
        assert a["sha256"]==hashlib.sha256(fixture[0]).hexdigest()
        assert b["seconds"]==pytest.approx(1)
        assert len(c.get(url(p),headers=headers(p)).json())==2
        assert c.get(url(p),headers=headers(other)).status_code==404
        assert c.get(url(other)+f"/{a['id']}/content",headers=headers(other)).status_code==404
        assert c.delete(url(other)+f"/{a['id']}",headers=headers(other)).status_code==404
    with TestClient(create_app(db)) as c:
        r=c.get(url(p)+f"/{a['id']}/content",headers=headers(p))
        assert r.content==fixture[0] and r.headers["content-type"]=="image/png"
        assert c.delete(url(p)+f"/{a['id']}",headers=headers(p)).status_code==204
        assert c.get(url(p)+f"/{a['id']}/content",headers=headers(p)).status_code==404


@pytest.mark.parametrize("data,kind,status",[(b"bad","character",422),(b"\x89PNG\r\n\x1a\n","character",422),
                                            (b"abc","film",422),(b"x"*(8*1024*1024+1),"scene",413)])
def test_invalid(tmp_path,data,kind,status):
    with TestClient(create_app(tmp_path/"data.db")) as c:
        p=project(c)
        assert c.post(url(p),headers=headers(p,kind),content=data).status_code==status
        assert c.get(url(p),headers=headers(p)).json()==[]


def test_project_delete_confirm_media(tmp_path,fixture):
    with TestClient(create_app(tmp_path/"data.db")) as c:
        p=project(c)
        a=upload(c,p,fixture[0])
        assert c.delete(f"/api/projects/{p}").status_code==409
        assert c.delete(f"/api/projects/{p}",headers={"X-Project-ID":p,"X-Confirm-Media-Count":"1"}).status_code==204
        with c.app.state.engine.connect() as conn:
            assert conn.exec_driver_sql("select count(*) from media_assets").scalar_one()==0


def test_wrong_kind_and_upload_rollback(tmp_path,fixture):
    with TestClient(create_app(tmp_path/"data.db")) as c:
        p=project(c)
        assert c.post(url(p),headers=headers(p,"clip"),content=fixture[0]).status_code==422
        with c.app.state.engine.begin() as conn:
            conn.exec_driver_sql("CREATE TRIGGER reject_asset BEFORE INSERT ON media_assets BEGIN SELECT RAISE(ABORT, 'test'); END")
        assert c.post(url(p),headers=headers(p),content=fixture[0]).status_code==503
        assert c.get(url(p),headers=headers(p)).json()==[]
