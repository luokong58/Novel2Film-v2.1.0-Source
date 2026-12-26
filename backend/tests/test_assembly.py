import hashlib
import subprocess
from uuid import uuid4
import pytest
from test_video import ctx,create,action
from test_media import fixture,upload
from test_chapters import headers
from test_studio_export import studio
from app.services.media_codec import tools_ready

pytestmark=pytest.mark.skipif(not tools_ready(),reason="FFmpeg required")

def ready(ctx,raw):
    c,n,d,path=ctx
    a=upload(c,n["project_id"],raw,"clip")
    j=create(ctx,"manual-kling",i=1).json()
    assert action(ctx,j["id"],"run").status_code==200
    return action(ctx,j["id"],"attach",{"asset_id":a["id"]}).json()

def body(ctx,ids):
    _,_,d,_=ctx
    return dict(run_id=d["stages"]["shots"]["id"],revision=d["revision"],title="潮声成片",task_ids=ids)

def post(ctx,ids):
    c,n,_,path=ctx
    return c.post(path+"/assemble",headers=headers(n),json=body(ctx,ids))

def test_assembly_audio_order_and_persistence(ctx,fixture,tmp_path):
    c,n,d,path=ctx
    job=create(ctx).json()
    mock=action(ctx,job["id"],"run").json()
    audio=tmp_path/"tone.mp4"
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=c=blue:s=128x96:r=25","-f","lavfi","-i","sine=frequency=440:sample_rate=44100","-t","1","-c:v","libx264","-threads","1","-pix_fmt","yuv420p","-c:a","aac",str(audio)],check=True)
    manual=ready(ctx,audio.read_bytes())
    r=post(ctx,[manual["id"],mock["id"]])
    assert r.status_code==201,r.text
    film=r.json()
    assert film["kind"]=="film" and film["has_audio"] and film["width"]==960 and film["height"]==540
    assert film["seconds"]==pytest.approx(2,abs=.2)
    assert film["details"]["contains_mock"] is True
    assert [x["task_id"] for x in film["details"]["clips"]]==[manual["id"],mock["id"]]
    assert [x["has_audio"] for x in film["details"]["clips"]]==[True,False]
    raw=c.get(f"/api/projects/{n['project_id']}/media/{film['id']}/content",headers=headers(n)).content
    assert hashlib.sha256(raw).hexdigest()==film["sha256"]
    dst=tmp_path/"film.mp4";dst.write_bytes(raw)
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(dst),"-f","null","-"],check=True)
    assert len(c.get(f"/api/projects/{n['project_id']}/media",headers=headers(n)).json())==3

def test_assembly_reject_invalid_stale_scope(ctx,fixture):
    c,n,d,path=ctx
    job=ready(ctx,fixture[1])
    assert post(ctx,[job["id"],job["id"]]).status_code==422
    assert post(ctx,[str(uuid4())]).status_code==404
    assert post(ctx,[create(ctx).json()["id"]]).status_code==409
    assert c.post(path+"/assemble",headers={"X-Project-ID":str(uuid4())},json=body(ctx,[job["id"]])).status_code==404
    studio(c,n,"analysis")
    assert post(ctx,[job["id"]]).status_code==409
    assert len(c.get(f"/api/projects/{n['project_id']}/media",headers=headers(n)).json())==1

def test_assembly_rollback(ctx,fixture):
    c,n,d,path=ctx
    job=ready(ctx,fixture[1])
    with c.app.state.engine.begin() as conn:
        conn.exec_driver_sql("CREATE TRIGGER fail_film BEFORE INSERT ON media_assets WHEN new.kind='film' BEGIN SELECT RAISE(ABORT, 'test'); END")
    assert post(ctx,[job["id"]]).status_code==503
    assert len(c.get(f"/api/projects/{n['project_id']}/media",headers=headers(n)).json())==1

def test_assembly_recheck_after_render(ctx,fixture,monkeypatch):
    c,n,d,path=ctx
    job=ready(ctx,fixture[1])
    from app.services import assembly
    render=assembly.render
    def stale(*a):
        output=render(*a)
        studio(c,n,"analysis")
        return output
    monkeypatch.setattr(assembly,"render",stale)
    assert post(ctx,[job["id"]]).status_code==409
    assert len(c.get(f"/api/projects/{n['project_id']}/media",headers=headers(n)).json())==1
