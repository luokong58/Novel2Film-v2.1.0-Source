"""Real Chromium + local Uvicorn + Vite production build, temporary DB only."""
import csv
import io
import json
from projects_e2e import (
    BACKEND, FRONTEND, HOST, PYTHON, PREVIEW, Path, TemporaryDirectory,
    free_port, os, server, sync_playwright, expect,
)


def exercise(page, site, folder):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    pid = page.request.post(site + "/api/projects", data={"name": "制作交付测试"}).json()["id"]
    h = {"X-Project-ID": pid}
    manuscript = "第一章 灯塔\n仅原文标识。\n林舟走进灯塔。“你好。”\n第二章 码头\n林舟看见旧船。"
    novel = page.request.post(site + f"/api/projects/{pid}/novel", headers=h,
                             data={"title": "渡口", "content": manuscript}).json()
    path = site + f"/api/novel/{novel['id']}/versions/{novel['version_id']}/studio"
    def current():
        return page.request.get(path, headers=h).json()
    def btn(label):
        return page.get_by_role("button", name=label, exact=True)
    def click(label):
        btn(label).click()
    def download(label, filename):
        with page.expect_download() as info:
            click(label)
        assert info.value.suggested_filename == filename
        destination = folder / filename
        info.value.save_as(destination)
        return destination.read_bytes()

    page.goto(site + "/projects/" + pid)
    page.locator(".openstudio").click()
    expect(btn("分场剧本 Markdown · 待完成")).to_be_disabled()
    click("运行全部")
    expect(page.locator("canvas")).to_be_visible()
    expect(page.locator(".studio-metrics")).to_contain_text("8 秒")
    expect(btn("视频提示词 TXT")).to_be_enabled()
    assert "仅原文标识" not in download("分场剧本 Markdown", "screenplay.md").decode()
    page.get_by_label("附带原文片段").check()
    assert "仅原文标识" in download("小说理解 Markdown", "analysis.md").decode()
    assert "未提交生成任务" in download("视频提示词 TXT", "video-prompts.txt").decode()

    # Edit a second shot while maintaining a first shot and the reference order.
    click("编辑结果")
    expect(page.get_by_label("编辑片段")).to_be_visible()
    if os.getenv("N2F_SCREENSHOT_DIR"):
        page.screenshot(path=str(Path(os.environ["N2F_SCREENSHOT_DIR"]) / "desktop-form.png"))

    page.get_by_label("编辑片段").select_option("1")
    page.locator(".studio-reference summary").click()
    expect(page.locator(".studio-reference")).to_contain_text("林舟看见旧船")
    page.get_by_label("画面", exact=True).fill("雨后渡船返航")
    duration = page.get_by_label("时长（秒）", exact=True)
    duration.fill("0")
    expect(btn("保存结果")).to_be_disabled()
    duration.fill("9")
    # Test form -> JSON -> form without losing draft.
    click("JSON 编辑")
    editor = page.get_by_label("阶段数据")
    drafted = json.loads(editor.input_value())
    assert drafted[1]["seconds"] == 9
    editor.fill("null")
    click("保存结果")
    expect(page.get_by_role("alert").filter(has_text="JSON 数组")).to_be_visible()
    assert current()["expected"] == 3
    click("表单编辑")
    expect(page.get_by_role("alert").filter(has_text="不符合表单格式")).to_be_visible()
    editor.fill(json.dumps(drafted, ensure_ascii=False))
    click("表单编辑")
    expect(page.get_by_label("画面", exact=True)).to_have_value("雨后渡船返航")
    # A real API write failure should retain the draft. Force a database failure.
    import sqlite3
    with sqlite3.connect(folder / "db.sqlite3") as conn:
        conn.execute("CREATE TRIGGER fail_stage BEFORE INSERT ON studio_runs BEGIN SELECT RAISE(ABORT, 'test'); END")
    click("保存结果")
    expect(page.get_by_role("alert").filter(has_text="数据库暂时不可用")).to_be_visible()
    expect(page.get_by_label("画面", exact=True)).to_have_value("雨后渡船返航")
    assert current()["expected"] == 3
    with sqlite3.connect(folder / "db.sqlite3") as conn:
        conn.execute("DROP TRIGGER fail_stage")
    click("保存结果")
    expect(page.locator(".studio-metrics")).to_contain_text("13 秒")
    d = current()
    assert d["expected"] == 4 and d["stages"]["shots"]["channel"]["edited"]
    csv_data = download("分镜表 CSV", "storyboard.csv")
    rows = list(csv.DictReader(io.StringIO(csv_data.decode("utf-8-sig"))))
    assert rows[1]["画面"] == "雨后渡船返航" and rows[1]["结束（秒）"] == "13"
    assert rows[0]["原文引用 UUID"] == drafted[0]["ref"]
    assert "含用户修订" in rows[1]["来源说明"]
    assert "雨后渡船返航" in download("视频提示词 TXT", "video-prompts.txt").decode()

    # Another session reruns a stage, so neither a stale export nor stale draft can overwrite.
    click("编辑结果")
    page.get_by_label("画面", exact=True).fill("尚未保存")
    r = page.request.post(path, headers=h, data=dict(stage="analysis", expected=4, revision=1))
    assert r.ok and r.json()["stages"]["shots"]["status"] == "stale"
    click("保存结果")
    expect(page.get_by_role("alert").filter(has_text="已变化")).to_be_visible()
    expect(page.get_by_label("画面", exact=True)).to_have_value("尚未保存")
    page.once("dialog", lambda dialog: dialog.accept())
    click("取消编辑")
    click("视频提示词 TXT")  # displayed state is stale; backend must still reject
    expect(page.get_by_role("alert").filter(has_text="已变化")).to_be_visible()
    click("刷新状态")
    expect(btn("视频提示词 TXT · 待完成")).to_be_disabled()
    page.get_by_role("button", name="小说理解 完成").click()
    click("编辑结果")
    page.get_by_label("摘要", exact=True).fill("新摘要")
    click("保存结果")
    expect(page.locator(".take p").filter(has_text="新摘要")).to_be_visible()
    page.get_by_role("button", name="分场剧本 需重跑").click()
    click("运行本阶段")
    expect(btn("编辑结果")).to_be_enabled()
    click("编辑结果")
    page.get_by_label("对白", exact=True).fill("新的对白")
    click("保存结果")
    expect(page.locator(".take p").filter(has_text="新的对白")).to_be_visible()
    assert "新的对白" in download("分场剧本 Markdown", "screenplay.md").decode()
    assert current()["stages"]["shots"]["status"] == "stale"

    click("关闭工作台")
    page.reload()
    page.locator(".openstudio").click()
    expect(btn("小说理解 Markdown")).to_be_enabled()
    assert "新摘要" in download("小说理解 Markdown", "analysis.md").decode()
    actual = page.request.get(site + f"/api/novel/{novel['id']}/content", headers=h).json()
    assert actual["content"] == manuscript
    # The existing dialog layout is usable at a narrow viewport as well.
    page.set_viewport_size({"width": 390, "height": 844})
    click("编辑结果")
    expect(page.get_by_label("摘要", exact=True)).to_be_visible()
    assert page.locator("dialog.studio").evaluate("(el) => el.scrollWidth <= el.clientWidth + 1")
    page.get_by_label("摘要", exact=True).scroll_into_view_if_needed()
    if os.getenv("N2F_SCREENSHOT_DIR"):
        page.screenshot(path=str(Path(os.environ["N2F_SCREENSHOT_DIR"]) / "mobile-form.png"))
    page.once("dialog", lambda dialog: dialog.accept())
    click("取消编辑")
    assert current()["expected"] == 8
    assert not errors, errors
    print("Production E2E: form, JSON validation, multi-row edit, database failure, conflict, stale export, all exports, source protection and refresh passed")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        folder = Path(folder)
        port, web = free_port(), free_port()
        api, site = f"http://{HOST}:{port}", f"http://{HOST}:{web}"
        with (
            server(BACKEND, [PYTHON, "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", str(port)],
                   api + "/api/health", NOVEL2FILM_DB_PATH=str(folder / "db.sqlite3"), N2F_ALLOW_CLOUD="0", LOCAL_MODEL=""),
            server(FRONTEND, ["node", "--input-type=module", "-e", PREVIEW],
                   site, TEST_PORT=str(web), TEST_API=api),
            sync_playwright() as pw,
        ):
            browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.set_default_timeout(8000)
            exercise(page, site, folder)
            browser.close()
