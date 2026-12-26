"""Optional end-to-end check. Build the frontend first. Uses a private SQLite file."""

import os
import socket
import sqlite3
import subprocess
import time
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

from chapters_e2e import chapters_after_restart, exercise_chapters, exercise_legacy_and_conflict
from txt_e2e import after_restart, exercise_txt
from versions_e2e import check_mixed_breaks, check_versions_after_restart, exercise_versions

FRONTEND = Path(__file__).resolve().parents[1]
BACKEND = FRONTEND.parent / "backend"
PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
HOST = "127.0.0.1"

# Override only the preview port and API target, so an open workspace is never used.
PREVIEW = """
import { preview } from "vite"
await preview({preview: {
  host: "127.0.0.1", port: Number(process.env.TEST_PORT), strictPort: true,
  proxy: {"/api": process.env.TEST_API}
}})
"""


def free_port():
    with socket.socket() as sock:
        sock.bind((HOST, 0))
        return sock.getsockname()[1]


@contextmanager
def server(folder, command, url, **env):
    http = build_opener(ProxyHandler({}))
    process = subprocess.Popen(command, cwd=folder, env={**os.environ, **env})
    try:
        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError(f"Server exited before it was ready: {url}")
            try:
                with http.open(url, timeout=1):
                    break
            except (URLError, TimeoutError):
                time.sleep(0.1)
        else:
            raise TimeoutError(url)
        yield
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)


def exercise(page, site, db):
    page.goto(site)
    expect(page.get_by_text("后端已连接", exact=True)).to_be_visible()
    expect(page.get_by_text("还没有项目", exact=True)).to_be_visible()

    def click(label):
        page.get_by_role("button", name=label, exact=True).click()

    cards = page.locator(".project-card")
    dialog = page.get_by_role("dialog")
    title = dialog.get_by_label("项目名称")
    note = dialog.get_by_label("项目描述")
    click("新建项目")
    expect(title).to_be_focused()
    title.fill("   ")
    click("创建项目")
    expect(dialog.get_by_role("alert")).to_contain_text("名称")
    title.fill("雾港来信")
    note.fill("一封寄往旧码头的信。")
    click("创建项目")
    expect(dialog).not_to_be_visible()
    expect(cards).to_have_count(1)

    click("新建项目")
    title.fill("山海之间")
    # Force a real write failure in the temporary database, then retry the same form.
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("""CREATE TRIGGER fail_write BEFORE INSERT ON projects
                        BEGIN SELECT RAISE(ABORT, 'test write failure'); END""")
        click("创建项目")
        expect(dialog.get_by_role("alert")).to_contain_text("数据库暂时不可用")
        expect(title).to_have_value("山海之间")
        conn.execute("DROP TRIGGER fail_write")
    click("创建项目")
    expect(dialog).not_to_be_visible()
    expect(cards).to_have_count(2)
    cards.filter(has_text="雾港来信").click()
    expect(page.get_by_role("heading", name="雾港来信")).to_be_visible()
    assert page.url.startswith(site + "/projects/")
    page.reload()
    expect(page.get_by_text("一封寄往旧码头的信。")).to_be_visible()
    expect(page.locator("time")).to_have_count(2)
    page.get_by_role("link", name="返回项目首页").click()
    expect(cards).to_have_count(2)
    cards.filter(has_text="雾港来信").click()
    page.get_by_role("button", name="编辑项目").click()
    edit_dialog = page.get_by_role("dialog")
    edit_name = edit_dialog.get_by_label("项目名称")
    edit_note = edit_dialog.get_by_label("项目描述")
    expect(edit_name).to_be_focused()
    edit_name.fill("雾港来信·修订版")
    edit_note.fill("修订后的改编构想。")
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("""CREATE TRIGGER fail_update BEFORE UPDATE ON projects
                        BEGIN SELECT RAISE(ABORT, 'test update failure'); END""")
        edit_dialog.get_by_role("button", name="保存修改").click()
        expect(edit_dialog.get_by_role("alert")).to_contain_text("数据库暂时不可用")
        expect(edit_name).to_have_value("雾港来信·修订版")
        conn.execute("DROP TRIGGER fail_update")
    edit_dialog.get_by_role("button", name="保存修改").click()
    expect(edit_dialog).not_to_be_visible()
    expect(page.get_by_role("heading", name="雾港来信·修订版")).to_be_visible()
    expect(page.get_by_text("修订后的改编构想。", exact=True)).to_be_visible()

    page.get_by_role("button", name="删除项目").click()
    delete_dialog = page.get_by_role("dialog")
    expect(delete_dialog).to_contain_text("此操作不可撤销")
    delete_dialog.get_by_role("button", name="取消").click()
    expect(delete_dialog).not_to_be_visible()
    expect(page.get_by_role("heading", name="雾港来信·修订版")).to_be_visible()

    page.get_by_role("button", name="删除项目").click()
    delete_dialog = page.get_by_role("dialog")
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("""CREATE TRIGGER fail_delete BEFORE DELETE ON projects
                        BEGIN SELECT RAISE(ABORT, 'test delete failure'); END""")
        delete_dialog.get_by_role("button", name="确认删除").click()
        expect(delete_dialog.get_by_role("alert")).to_contain_text("数据库暂时不可用")
        conn.execute("DROP TRIGGER fail_delete")
    delete_dialog.get_by_role("button", name="确认删除").click()
    expect(page).to_have_url(site + "/")
    expect(cards).to_have_count(1)
    expect(cards).not_to_contain_text("雾港来信·修订版")
    cards.filter(has_text="山海之间").click()
    survivor_url = page.url
    exercise_novels(page, db, site, survivor_url.rsplit("/", 1)[1])
    page.goto(f"{site}/projects/{uuid4()}")
    expect(page.get_by_role("alert")).to_contain_text("项目不存在")
    page.goto(f"{site}/projects/invalid")
    expect(page.get_by_role("alert")).to_contain_text("编号格式无效")
    return survivor_url


MANUSCRIPT = "  第一幕，雨落在长街。🌧\n\n　她把信折好，放回抽屉。\n"


def exercise_novels(page, db, site, project_id):
    expect(page.get_by_role("heading", level=2, name="小说原文 0", exact=True)).to_be_visible()
    expect(page.get_by_role("heading", level=3, name="还没有小说原文", exact=True)).to_be_visible()
    page.get_by_role("button", name="添加小说").click()
    dialog = page.get_by_role("dialog")
    title = dialog.get_by_label("小说名称")
    content = dialog.get_by_label("小说正文")
    submit = dialog.get_by_role("button", name="保存原文")
    expect(title).to_be_focused()
    title.fill("春潮")
    content.fill("　\n ")
    submit.click()
    expect(dialog.get_by_role("alert")).to_contain_text("不能全为空白")
    content.fill(MANUSCRIPT)
    expect(dialog.get_by_text(f"{len(MANUSCRIPT)} 字符", exact=True)).to_be_visible()
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("""CREATE TRIGGER fail_original AFTER INSERT ON novel_versions
                        BEGIN SELECT RAISE(FAIL, 'reject novel insert'); END""")
        submit.click()
        expect(dialog.get_by_role("alert")).to_contain_text("数据库暂时不可用")
        expect(title).to_have_value("春潮")
        expect(content).to_have_value(MANUSCRIPT)
        assert conn.execute("SELECT COUNT(*) FROM novel_sources").fetchone() == (0,)
        conn.execute("DROP TRIGGER fail_original")
    submit.click()
    expect(dialog).not_to_be_visible()
    rows = page.locator(".novel-row")
    expect(rows).to_have_count(1)
    for field in ("春潮", "直接粘贴", "V1", f"{len(MANUSCRIPT)} 字符", "更新于"):
        expect(rows.first).to_contain_text(field)
    page.get_by_role("button", name="添加小说").click()
    title.fill("旧车站")
    content.fill("最后一班慢车开进了山谷。")
    submit.click()
    expect(rows).to_have_count(2)
    page.reload()
    expect(rows).to_have_count(2)
    for width in (320, 390, 768, 1024, 1440):
        page.set_viewport_size({"width": width, "height": 850})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
    check_manuscript(page)
    rows.filter(has_text="旧车站").click()
    expect(dialog.get_by_role("article")).to_have_text("最后一班慢车开进了山谷。")
    dialog.get_by_role("button", name="关闭").click()
    page.get_by_role("button", name="删除项目").click()
    expect(dialog).to_contain_text("2 部小说的全部版本")
    dialog.get_by_role("button", name="取消").click()
    expect(rows).to_have_count(2)

    # A second tab creates a new source while a stale confirmation is open.
    page.get_by_role("button", name="删除项目").click()
    expect(dialog).to_contain_text("2 部小说的全部版本")
    added = page.request.post(
        f"{site}/api/projects/{project_id}/novel", headers={"X-Project-ID": project_id},
        data={"title": "新稿", "content": "不能被旧页面删除。"},
    )
    assert added.status == 201
    dialog.get_by_role("button", name="确认删除").click()
    expect(dialog.get_by_role("alert")).to_contain_text("重新确认")
    dialog.get_by_role("button", name="取消").click()
    page.reload()
    expect(rows).to_have_count(3)


def check_manuscript(page, count=2):
    rows = page.locator(".novel-row")
    expect(rows).to_have_count(count)
    rows.filter(has_text="春潮").click()
    article = page.get_by_role("article", name="小说正文")
    expect(article).to_be_visible()
    assert article.text_content() == MANUSCRIPT
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog")).not_to_be_visible()


def run(db):
    port = free_port()
    api = f"http://{HOST}:{port}"
    backend = [PYTHON, "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", str(port)]
    web_port = free_port()
    while web_port == port:
        web_port = free_port()
    site = f"http://{HOST}:{web_port}"

    def start_api():
        return server(BACKEND, backend, api + "/api/health", NOVEL2FILM_DB_PATH=str(db))

    with server(FRONTEND, ["node", "--input-type=module", "-e", PREVIEW],
                site, TEST_PORT=str(web_port), TEST_API=api), sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE"))
        try:
            context = browser.new_context(locale="zh-CN")
            page = context.new_page()
            errors = []
            context.on("weberror", lambda error: errors.append(str(error)))
            with start_api():
                if not db.is_file():
                    raise RuntimeError("Temporary database was not initialized")
                detail_url = exercise(page, site, db)
            page.get_by_role("button", name="重新检测").click()
            expect(page.get_by_text("无法连接后端", exact=True)).to_be_visible()
            with start_api():
                page.get_by_role("button", name="重新检测").click()
                expect(page.get_by_text("后端已连接", exact=True)).to_be_visible()
                page.goto(detail_url)
                expect(page.get_by_role("heading", name="山海之间")).to_be_visible()
                check_manuscript(page, count=3)
                page.goto(site)
                expect(page.locator(".project-card")).to_have_count(1)
                for width in (320, 390, 768, 1024, 1440):
                    page.set_viewport_size({"width": width, "height": 850})
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
                page.goto(detail_url)
                exercise_txt(page, db)
            with start_api():
                after_restart(page, db)
                check_manuscript(page, count=5)
                version_url = exercise_versions(page, db, site)
            with start_api():
                check_versions_after_restart(page, db, version_url)
                check_mixed_breaks(page)
                chapters = exercise_chapters(page, db, site)
            with start_api():
                chapters_after_restart(page, db, *chapters)
                exercise_legacy_and_conflict(page, db, site)
            assert not errors, errors
        finally:
            browser.close()


if __name__ == "__main__":
    with TemporaryDirectory(prefix="novel2film-") as folder:
        run(Path(folder) / "projects.sqlite3")
    print("Project, paste, TXT, edit, history, comparison, restore, chapters, segments and restart UI checks passed")
