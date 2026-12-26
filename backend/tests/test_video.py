from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.services.media_codec import tools_ready
from test_media import upload,fixture
from test_chapters import book, base, headers
from test_studio_export import studio

@pytest.fixture
def ctx(tmp_path):
    with TestClient(create_app(tmp_path/"media.db")) as c:
        n=book(c,story="第一章 港口\n林舟走进灯塔。\n第二章 月台\n林舟看见旧船。")
        for s in ("analysis","script","shots"): d=studio(c,n,s)
        yield c,n,d,base(n)+"/video-tasks"


def create(ctx,provider="mock",i=0,**kw):
    c,n,d,path=ctx
    body=dict(run_id=d["stages"]["shots"]["id"],revision=d["revision"],
              ref=d["stages"]["shots"]["output"][i]["ref"],provider=provider,prompt="船只靠岸",seconds=1,**kw)
    return c.post(path,headers=headers(n),json=body)


def action(ctx,id,name,body=None):
    c,n,d,path=ctx
    return c.post(path+f"/{id}/{name}",headers=headers(n),json=body or {})


@pytest.mark.skipif(not tools_ready(),reason="FFmpeg required")
def test_mock_task_and_link(ctx,fixture):
    c,n,d,path=ctx
    a=upload(c,n["project_id"],fixture[0])
    r=create(ctx,reference_id=a["id"])
    assert r.status_code==201,r.text
    job=r.json()
    assert job["status"]=="draft"
    r=action(ctx,job["id"],"run")
    assert r.status_code==200,r.text
    job=r.json()
    assert job["status"]=="succeeded" and job["output_id"]
    p=n["project_id"]
    media=c.get(f"/api/projects/{p}/media",headers=headers(n)).json()
    clip=next(x for x in media if x["id"]==job["output_id"])
    assert clip["origin"]=="mock" and clip["seconds"]==pytest.approx(1)
    assert c.delete(f"/api/projects/{p}/media/{a['id']}",headers=headers(n)).status_code==409
    assert c.delete(f"/api/projects/{p}/media/{clip['id']}",headers=headers(n)).status_code==409
    assert action(ctx,job["id"],"run").status_code==409
    assert c.get(path,headers={"X-Project-ID":str(uuid4())}).status_code==404
    assert c.delete(f"/api/projects/{p}",headers={**headers(n),"X-Confirm-Novel-Count":"1","X-Confirm-Media-Count":"2"}).status_code==204


@pytest.mark.skipif(not tools_ready(),reason="FFmpeg required")
def test_manual_task_attach(ctx,fixture):
    c,n,d,path=ctx
    r=create(ctx,"manual-kling")
    assert r.status_code==201
    id=r.json()["id"]
    assert action(ctx,id,"run").json()["status"]=="awaiting_import"
    asset=upload(c,n["project_id"],fixture[1],"clip")
    assert action(ctx,id,"attach",{"asset_id":asset["id"]}).json()["status"]=="succeeded"
    assert action(ctx,id,"attach",{"asset_id":asset["id"]}).status_code==409


def test_invalid_scope_and_stale(ctx):
    c,n,d,path=ctx
    j=create(ctx).json()
    r=c.post(path,headers=headers(n),json={"run_id":999,"revision":1,"ref":j["ref"],"provider":"mock","prompt":"p","seconds":1})
    assert r.status_code==409
    studio(c,n,"analysis")
    assert action(ctx,j["id"],"run").status_code==409
    assert c.get(path,headers=headers(n)).json()["jobs"][0]["stale"] is True
    assert action(ctx,j["id"],"abandon").json()["status"]=="canceled"

@pytest.mark.skipif(not tools_ready(),reason="FFmpeg required")
def test_failed_asset_commit(ctx):
    c,n,d,path=ctx
    job=create(ctx).json()
    with c.app.state.engine.begin() as conn:
        conn.exec_driver_sql("CREATE TRIGGER fail_mock BEFORE INSERT ON media_assets BEGIN SELECT RAISE(ABORT, 'test'); END")
    r=action(ctx,job["id"],"run")
    assert r.status_code==200 and r.json()["status"]=="failed" and not r.json()["output_id"]
    assert c.get(f"/api/projects/{n['project_id']}/media",headers=headers(n)).json()==[]


def test_project_wide_task_history(ctx):
    c,n,d,path=ctx
    job=create(ctx).json()
    p=n["project_id"]
    endpoint=f"/api/projects/{p}/video-tasks"
    studio(c,n,"analysis")
    r=c.get(endpoint,headers=headers(n))
    assert r.status_code==200 and r.json()["jobs"][0]["id"]==job["id"]
    assert r.json()["jobs"][0]["version_id"]==n["version_id"]
    assert c.get(endpoint,headers={"X-Project-ID":str(uuid4())}).status_code==404
    assert action(ctx,job["id"],"abandon").json()["status"]=="canceled"
    assert c.get(endpoint,headers=headers(n)).json()["jobs"][0]["status"]=="canceled"
