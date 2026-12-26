import pytest, json
from app.providers import text
from app.services.chapters import ChapterError


def test_policy(monkeypatch):
    monkeypatch.setenv("LOCAL_MODEL", "")
    monkeypatch.setenv("N2F_AUTO_ANALYSIS", "local")
    monkeypatch.setenv("LOCAL_CHAR_LIMIT", "100")
    assert text.choose("auto", False)["name"] == "mock"
    monkeypatch.setenv("LOCAL_MODEL", "model")
    assert text.choose("auto", False)["name"] == "local"
    with pytest.raises(ChapterError):
        text.choose("openai", False)


@pytest.mark.parametrize("name", text.NAMES[1:])
def test_transport(name, monkeypatch):
    import io

    monkeypatch.setenv("N2F_ALLOW_CLOUD", "1")
    monkeypatch.setenv(name.upper() + "_API_KEY", "test")
    monkeypatch.setenv(name.upper() + "_MODEL", "model")

    class Fake:
        def open(self, req, timeout):
            assert timeout == 60 and "test" not in req.full_url
            data = {
                "choices": [{"message": {"content": "[1]"}}],
                "content": [{"text": "[1]"}],
                "candidates": [{"content": {"parts": [{"text": "[1]"}]}}],
            }
            return io.BytesIO(json.dumps(data).encode())

    monkeypatch.setattr(text.urllib.request, "build_opener", lambda *args: Fake())
    assert text.generate(text.choose(name, True), "hello") == [1]


from app.pipeline.story import create, validate
from uuid import uuid4


def demo(stage="analysis", previous=None):
    return create(stage, {"name": "mock"}, S, previous, "水彩")


S = {str(uuid4()): "林舟走进灯塔。“有人吗？”"}


def test_analysis():
    row = demo()[0]
    assert row["location"] == "灯塔" and "林舟" in row["characters"]
    with pytest.raises(ValueError):
        validate("analysis", S, [dict(row, ref=str(uuid4()))])


def test_script():
    scene = demo("script", demo())[0]
    assert scene["dialogue"] == "有人吗？" and scene["ref"] == next(iter(S))


def test_shot():
    shot = demo("shots", demo("script", demo()))[0]
    assert shot["sound"] == "有人吗？" and "水彩" in shot["visual"]
    with pytest.raises(ValueError):
        validate("shots", S, [dict(shot, seconds=0)])


from app.main import create_app
from fastapi.testclient import TestClient


def setup(c):
    p = c.post("/api/projects", json={"name": "A"}).json()["id"]
    h = {"X-Project-ID": p}
    n = c.post(
        "/api/projects/" + p + "/novel",
        headers=h,
        json={"title": "Test", "content": "林舟走进灯塔。“有人吗？”"},
    ).json()
    return "/api/novel/" + n["id"] + "/versions/" + n["version_id"] + "/studio", h


def test_runner(tmp_path, monkeypatch):
    db = tmp_path / "run.db"
    with TestClient(create_app(db)) as c:
        url, h = setup(c)
        assert c.get(url, headers={"X-Project-ID": str(uuid4())}).status_code == 404

        def run(stage, i, **kw):
            return c.post(
                url, headers=h, json=dict(stage=stage, expected=i, revision=1, **kw)
            )

        assert run("shots", 0).status_code == 409
        for i, k in enumerate(["analysis", "script", "shots"]):
            d = run(k, i).json()
            assert "stages" in d, (i, d)
            assert d["stages"][k]["status"] == "success"
        assert run("analysis", 0).status_code == 409
        a = d["stages"]["analysis"]["output"]
        a[0]["event"] = "新事件"
        assert run("analysis", 3, edit=a).json()["stages"]["shots"]["status"] == "stale"
        monkeypatch.setattr("app.pipeline.runner.create", lambda *args: 1 / 0)
        assert run("script", 4).json()["stages"]["script"]["status"] == "failed"
        monkeypatch.undo()
    with TestClient(create_app(db)) as c:
        assert c.get(url, headers=h).json()["expected"] == 5
        assert (
            c.post(
                url, headers=h, json=dict(stage="script", expected=5, revision=1)
            ).json()["stages"]["script"]["status"]
            == "success"
        )


def test_ten_links(tmp_path):
    from pathlib import Path

    manuscript = (Path(__file__).parents[2] / "examples/潮汐电台.txt").read_text(
        encoding="utf8"
    )
    with TestClient(create_app(tmp_path / "links.db")) as c:
        _, h = setup(c)
        n = c.post(
            "/api/projects/" + h["X-Project-ID"] + "/novel",
            headers=h,
            json={"title": "Radio", "content": manuscript},
        ).json()
        path = "/api/novel/" + n["id"] + "/versions/" + n["version_id"]
        d = c.get(path + "/studio", headers=h).json()
        for k in ["analysis", "script", "shots"]:
            d = c.post(
                path + "/studio",
                headers=h,
                json=dict(stage=k, expected=d["expected"], revision=1),
            ).json()
            assert [r["ref"] for r in d["stages"][k]["output"]] == list(d["sources"])
        assert len(d["sources"]) == 10
        assert (
            "".join(
                c.get(path + "/references/" + ref, headers=h).json()["content"]
                for ref in d["sources"]
            )
            == manuscript
        )


def test_auto_limit(monkeypatch):
    monkeypatch.setenv("LOCAL_MODEL", "local")
    monkeypatch.setenv("N2F_AUTO_SCRIPT", "mock")
    monkeypatch.setenv("N2F_AUTO_ANALYSIS", "local")
    monkeypatch.setenv("LOCAL_CHAR_LIMIT", "100")
    assert text.choose("auto", False, "analysis", 100)["name"] == "local"
    assert text.choose("auto", False, "analysis", 101)["name"] == "mock"
    assert text.choose("auto", False, "script", 10)["name"] == "mock"


def test_bad_result_and_delete(tmp_path, monkeypatch):
    with TestClient(create_app(tmp_path / "project.db")) as c:
        url, h = setup(c)
        monkeypatch.setattr(
            "app.pipeline.runner.create",
            lambda *args: (_ for _ in ()).throw(ValueError("private payload")),
        )
        r = c.post(url, headers=h, json=dict(stage="analysis", revision=1, expected=0))
        assert "private payload" not in r.text
        assert r.json()["stages"]["analysis"]["channel"]["failure"]
        assert (
            c.post(
                url,
                headers=h,
                json=dict(stage="analysis", revision=1, expected=1, consent="true"),
            ).status_code
            == 422
        )
        from sqlalchemy import text as sql

        with c.app.state.engine.begin() as conn:
            conn.execute(sql("DELETE FROM projects"))
            assert conn.scalar(sql("SELECT count(*) FROM studio_runs")) == 0
