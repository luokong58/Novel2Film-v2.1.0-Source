from app.providers import video as provider
from test_video import ctx,create,action
import pytest
import json
from urllib.parse import urlsplit

@pytest.fixture
def cloud(monkeypatch):
    monkeypatch.setenv("N2F_ALLOW_VIDEO_CLOUD","1")
    monkeypatch.setenv("KLING_VIDEO_API_KEY","fixture-not-real")
    monkeypatch.setenv("SEEDANCE_VIDEO_API_KEY","fixture-not-real")
    monkeypatch.setenv("SEEDANCE_VIDEO_MODEL","doubao-seedance-fixture")


@pytest.mark.parametrize("name",["kling","seedance"])
def test_remote_adapter_opt_in_and_state(ctx,cloud,monkeypatch,name):
    c,n,d,path=ctx
    calls=[]
    def fake(p,url,body=None):
        calls.append((p,url,body))
        assert p==name and "fixture-not-real" not in json.dumps([url,body])
        if body is not None:
            assert urlsplit(url).scheme=="https"
            if p=="kling":
                assert url==provider.KLING_BASE+"/text-to-video/kling-4.0-flash"
                assert body["settings"]["duration"]==4
                assert body["options"]["external_task_id"]
                return {"code":0,"data":{"id":"test-id","status":"submitted"}}
            assert url==provider.SEEDANCE_URL and body["duration"]==4 and body["content"][0]["type"]=="text"
            return {"id":"test-id"}
        if p=="kling":
            assert url==provider.KLING_BASE+"/tasks?task_ids=test-id"
            return {"code":0,"data":[{"id":"test-id","status":"succeeded","outputs":[{"type":"video","url":"https://cdn.klingai.com/sample.mp4?private=token"}]}]}
        assert url==provider.SEEDANCE_URL+"/test-id"
        return {"id":"test-id","status":"succeeded","content":{"video_url":"https://test.volces.com/sample.mp4?private=token"}}
    monkeypatch.setattr(provider,"transport",fake)
    r=c.post(path,headers={"X-Project-ID":n["project_id"]},json={"run_id":d["stages"]["shots"]["id"],"revision":1,"ref":d["stages"]["shots"]["output"][0]["ref"],"provider":name,"seconds":4,"prompt":"海边灯塔"})
    assert r.status_code==201,r.text
    job=r.json()
    assert action(ctx,job["id"],"run").status_code==409 and not calls
    result=action(ctx,job["id"],"run",{"consent":True})
    assert result.status_code==200 and result.json()["status"]=="remote_queued"
    assert action(ctx,job["id"],"run",{"consent":True}).status_code==409 and len(calls)==1
    result=action(ctx,job["id"],"poll")
    assert result.status_code==200 and result.json()["status"]=="remote_ready" and result.json()["result_url"].startswith("https://")
    listing=c.get(path,headers={"X-Project-ID":n["project_id"]}).text
    assert "private=token" not in listing and "fixture-not-real" not in listing
    assert len(calls)==2


def test_disabled_and_ambiguous(ctx,cloud,monkeypatch):
    c,n,d,path=ctx
    body={"run_id":d["stages"]["shots"]["id"],"revision":1,"ref":d["stages"]["shots"]["output"][0]["ref"],"provider":"kling","seconds":4,"prompt":"船"}
    h={"X-Project-ID":n["project_id"]}
    monkeypatch.setenv("N2F_ALLOW_VIDEO_CLOUD","0")
    assert c.post(path,headers=h,json=body).status_code==409
    monkeypatch.setenv("N2F_ALLOW_VIDEO_CLOUD","1")
    j=c.post(path,headers=h,json=body).json()
    call=[]
    def fail(*args):
        call.append(args)
        raise provider.ProviderFault("供应商超时，请确认")
    monkeypatch.setattr(provider,"transport",fail)
    r=action(ctx,j["id"],"run",{"consent":True})
    assert r.json()["status"]=="unknown"
    assert action(ctx,j["id"],"run",{"consent":True}).status_code==409 and len(call)==1
    assert action(ctx,j["id"],"abandon").json()["status"]=="abandoned"


@pytest.mark.parametrize("url",["javascript:alert(1)","http://test.volces.com/x","https://klingai.com.evil.test/x","https://key@klingai.com/x","https://127.0.0.1/x","https://test.volces.com:9999/x"])
def test_reject_untrusted_result_urls(url):
    assert provider.safe_url(url) is None
