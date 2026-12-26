"""Run after build. No remote calls. Files are exported to a temporary directory."""

from projects_e2e import *
import sys, runpy, json

sys.path.insert(0, str(BACKEND))
fixtures = runpy.run_path(str(BACKEND / "tests/test_documents.py"))


def exercise_studio(page, site, folder):
    pid = page.request.post(site + "/api/projects", data={"name": "电影"}).json()["id"]
    page.goto(site + "/projects/" + pid)

    def click(name):
        page.get_by_role("button", name=name, exact=True).click(timeout=5000)

    for ext in ["docx", "pdf"]:
        page.locator('input[accept*="docx"]').set_input_files(
            {
                "name": "story." + ext,
                "mimeType": "application/octet-stream",
                "buffer": fixtures["word" if ext == "docx" else "pdf"](),
            }
        )
        expect(page.locator("dialog pre")).to_contain_text(
            "渡船" if ext == "docx" else "Ferry"
        )
        click("确认保存文档")
        expect(page.locator(".novel-row").filter(has_text=ext.upper())).to_have_count(1)
    page.reload()
    page.locator(".openstudio").first.click()
    click("运行全部")
    expect(page.locator("canvas")).to_be_visible()
    page.locator(".take summary").first.click()
    expect(page.locator(".take details")).to_contain_text("Ferry")

    def download(label, ext):
        with page.expect_download(timeout=12000) as download:
            click(label)
        path = folder / ("output." + ext)
        download.value.save_as(path)
        return path.read_bytes()

    d = json.loads(download("导出 JSON", "json"))
    assert d["expected"] == 3 and d["stages"]["shots"]["channel"]["name"] == "mock"
    assert download("保存关键帧 PNG", "png").startswith(b"\x89PNG")
    assert download("录制全部 WebM · 4 秒", "webm").startswith(
        bytes.fromhex("1a45dfa3")
    )
    import shutil

    if shutil.which("ffmpeg"):
        for ext in ("webm", "png"):
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-xerror",
                    "-i",
                    str(folder / ("output." + ext)),
                    "-f",
                    "null",
                    "-",
                ],
                check=True,
            )
    click("编辑结果")
    click("JSON 编辑")
    editor = page.get_by_label("阶段数据")
    rows = json.loads(editor.input_value())
    rows[0]["visual"] = "渡船返航"
    editor.fill(json.dumps(rows))
    click("保存结果")
    expect(page.locator(".take p").filter(has_text="渡船返航")).to_be_visible()
    click("关闭工作台")
    page.reload()
    page.locator(".openstudio").first.click()
    page.get_by_role("button", name="影视分镜 完成").click(timeout=5000)
    expect(page.locator(".take p").filter(has_text="渡船返航")).to_be_visible()
    print("DOCX PDF, Mock flow, trace, JSON, PNG, WebM and persistent edit passed")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        port = free_port()
        web = free_port()
        api = f"http://{HOST}:{port}"
        site = f"http://{HOST}:{web}"
        with (
            server(
                BACKEND,
                [
                    PYTHON,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    HOST,
                    "--port",
                    str(port),
                ],
                api + "/api/health",
                NOVEL2FILM_DB_PATH=str(Path(folder) / "db.sqlite3"),
            ),
            server(
                FRONTEND,
                ["node", "--input-type=module", "-e", PREVIEW],
                site,
                TEST_PORT=str(web),
                TEST_API=api,
            ),
            sync_playwright() as pw,
        ):
            browser = pw.chromium.launch(
                executable_path=os.getenv("CHROMIUM_EXECUTABLE")
            )
            page = browser.new_page()
            page.on("pageerror", lambda e: print(e))
            page.set_default_timeout(6000)
            exercise_studio(page, site, Path(folder))
            browser.close()
