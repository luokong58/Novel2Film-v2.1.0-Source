"""Production exports use current committed results and never invoke a provider."""
import csv
import io
import sqlite3
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.studio_export import spreadsheet_cell
from test_chapters import book, project, headers, base, versions, update, read

MANUSCRIPT = (
    "第一章 渡口\r\n仅在原稿的秘密标记。\r\n林舟走进灯塔。“有人吗？”\r\n"
    "第二章 码头\r\n林舟看见旧船。“再见。”\r\n"
)
FORMATS = ("analysis-md", "script-md", "storyboard-csv", "video-prompts")


def studio(c, novel, stage=None, **kwargs):
    url = base(novel) + "/studio"
    d = c.get(url, headers=headers(novel)).json()
    if stage:
        response = c.post(url, headers=headers(novel),
                          json=dict(stage=stage, expected=d["expected"], revision=d["revision"], **kwargs))
        assert response.status_code == 200, response.text[:200]
        d = response.json()
        assert d["stages"][stage]["status"] == "success"
    return d


def export(c, novel, kind, data, **kwargs):
    params = dict(expected=data["expected"], revision=data["revision"], **kwargs)
    return c.get(base(novel) + f"/studio/export/{kind}", headers=headers(novel), params=params)


def csv_rows(r):
    assert r.content.startswith(b"\xef\xbb\xbf")
    return list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"), newline="")))


@pytest.fixture
def ready(tmp_path, monkeypatch):
    db = tmp_path / "private.sqlite3"
    with TestClient(create_app(db)) as c:
        novel = book(c, story=MANUSCRIPT)
        for stage in ("analysis", "script", "shots"):
            data = studio(c, novel, stage)
        assert len(data["sources"]) == 2
        # After preparing the data, exports cannot call even the mock generator.
        monkeypatch.setattr("app.pipeline.runner.create", lambda *args: pytest.fail("provider invoked"))
        yield c, novel, data, db


@pytest.mark.parametrize("kind,media,name", [
    ("analysis-md", "text/markdown", "analysis.md"),
    ("script-md", "text/markdown", "screenplay.md"),
    ("storyboard-csv", "text/csv", "storyboard.csv"),
    ("video-prompts", "text/plain", "video-prompts.txt"),
])
def test_download_metadata_and_source_opt_in(ready, kind, media, name):
    c, novel, data, db = ready
    r = export(c, novel, kind, data)
    assert r.status_code == 200, r.text[:200]
    assert r.headers["content-type"].startswith(media)
    assert r.headers["content-disposition"] == f'attachment; filename="{name}"'
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "Mock 规则演示，非真实 AI 生成" in r.text
    assert novel["version_id"] in r.text
    assert all(ref in r.text for ref in data["sources"])
    assert "仅在原稿的秘密标记" not in r.text
    included = export(c, novel, kind, data, include_source=True)
    assert ("仅在原稿的秘密标记" in included.text) == (kind != "video-prompts")
    if kind == "storyboard-csv":
        rows = csv_rows(included)
        assert [x["原文片段"] for x in rows] == list(data["sources"].values())
        assert [x["原文引用 UUID"] for x in rows] == list(data["sources"])
        assert [(x["开始（秒）"], x["结束（秒）"]) for x in rows] == [("0", "4"), ("4", "8")]
    if kind == "video-prompts":
        assert "未提交生成任务" in r.text and "画面提示词" in r.text
        assert "0–4s" in r.text and "4–8s" in r.text
    assert studio(c, novel) == data
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT count(*) FROM studio_runs").fetchone()[0] == 3
        assert conn.execute("SELECT content FROM novel_versions").fetchone()[0] == MANUSCRIPT


@pytest.mark.parametrize("value", ["=HYPERLINK(1)", "+1", "-1", "@a", "  =1", "\tdata", "\rdata",
                                  "\u3000＝1", "\ufeff=1", "\u200b@x", "\n=1"])
def test_spreadsheet_formula_escape(value):
    assert spreadsheet_cell(value) == "'" + value


def test_preserve_csv_and_markdown_data(ready):
    c, novel, d, _ = ready
    # Editing must not call the provider. User corrections append a result.
    rows = d["stages"]["shots"]["output"]
    rows[0]["visual"] = '=危险公式,"引号"\n第二行'
    rows[0]["seconds"] = 7
    d = studio(c, novel, "shots", edit=rows)
    result = csv_rows(export(c, novel, "storyboard-csv", d))
    assert result[0]["画面"] == "'" + rows[0]["visual"]
    assert result[0]["结束（秒）"] == "7" and result[1]["开始（秒）"] == "7"
    assert result[1]["结束（秒）"] == "11"
    assert "含用户修订" in result[0]["来源说明"]
    script = d["stages"]["script"]["output"]
    script[0]["dialogue"] = '<script>alert(1)</script>\n![remote](https://example.test/a)\n你好'
    next_d = studio(c, novel, "script", edit=script)
    md = export(c, novel, "script-md", next_d).text
    assert "<script>" not in md and "&lt;script&gt;" in md
    assert "![remote]" not in md and "> 你好" in md and "含用户修订" in md
    assert export(c, novel, "video-prompts", next_d).status_code == 409
    assert export(c, novel, "storyboard-csv", d).status_code == 409


@pytest.mark.parametrize("kind", FORMATS)
def test_pending_stage(tmp_path, kind):
    with TestClient(create_app(tmp_path / "empty.db")) as c:
        n = book(c, story=MANUSCRIPT)
        r = export(c, n, kind, studio(c, n))
        assert r.status_code == 409 and r.json()["error"]["code"] == "NOT_READY"


def test_scope_and_revision(ready):
    c, n, d, _ = ready
    url = base(n) + "/studio/export/script-md"
    params = dict(expected=d["expected"], revision=d["revision"])
    assert c.get(url, params=params, headers={"X-Project-ID": str(uuid4())}).status_code == 404
    another = book(c, pid=n["project_id"], story=MANUSCRIPT)
    cross = url.replace(n["id"], another["id"])
    assert c.get(cross, params=params, headers=headers(n)).status_code == 404
    assert c.get(url, params=params).status_code == 422
    assert c.get(url, params={**params, "expected": -1}, headers=headers(n)).status_code == 422
    assert c.get(url.replace("script-md", "bad"), params=params, headers=headers(n)).status_code == 422
    assert export(c, n, "script-md", {**d, "expected": 0}).status_code == 409
    chapter = read(c, n)["chapters"][0]
    r = update(c, n, action="rename", chapter_id=chapter["id"], title="新章名")
    assert r.status_code == 200
    assert export(c, n, "script-md", d).status_code == 409
    assert export(c, n, "script-md", studio(c, n)).status_code == 409


def test_old_version_and_restart(ready):
    c, n, d, db = ready
    with TestClient(create_app(db)) as restarted:
        assert export(restarted, n, "script-md", d).status_code == 200
    new = c.post(versions(n), headers=headers(n), json={
        "expected_version_id": n["version_id"], "content": MANUSCRIPT + "\n新结尾。",
    })
    assert new.status_code == 201
    assert export(c, n, "script-md", d).status_code == 409
    assert studio(c, n)["current"] is False
