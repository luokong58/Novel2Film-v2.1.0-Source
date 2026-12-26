"""Exercise the packaged WebView2 UI in an explicitly disposable, empty profile."""
import argparse
import hashlib
import runpy
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
from txt_e2e import choose
from versions_e2e import button

fixtures = runpy.run_path(str(Path(__file__).resolve().parents[2] / "backend/tests/test_documents.py"))


def writing(page):
    button(page, "新建项目").click()
    page.get_by_label("项目名称").fill("桌面验收")
    button(page, "创建项目").click()
    page.locator(".project-card").filter(has_text="桌面验收").click()
    text = "第一章 进站\n小林在站台等车。\n第二章 车厢\n窗外开始下雨。"
    choose(page, text.encode("utf-8-sig"), "站台 短篇.txt")
    button(page, "确认导入").click()
    page.locator(".novel-row").click()
    expect(page.get_by_role("article", name="小说正文")).to_contain_text("小林在站台等车")
    button(page, "编辑原文").click()
    page.get_by_label("编辑原文", exact=True).fill(text + "\n列车启动了。")
    button(page, "保存修改").click()
    expect(page.get_by_role("dialog").get_by_role("status")).to_contain_text("已保存为 V2")
    button(page, "历史版本").click()
    expect(page.locator(".version-list button")).to_have_count(2)
    page.reload()
    page.locator(".novel-row").click()
    button(page, "章节目录").click()
    rows = page.locator(".chapter-list button")
    expect(rows).to_have_count(2)
    button(page, "改章名").click()
    page.get_by_label("章节名称").fill("雨中站台")
    button(page, "保存章名").click()
    expect(rows.first).to_contain_text("雨中站台")
    page.reload()
    print("Project / TXT / revision V2 / chapters passed")
    for ext, factory, expected in [("docx", "word", "渡船"), ("pdf", "pdf", "Ferry")]:
        page.locator('input[accept*="docx"]').set_input_files({
            "name": "文档 样本." + ext, "mimeType": "application/octet-stream",
            "buffer": fixtures[factory](),
        })
        expect(page.locator("dialog pre")).to_contain_text(expected, timeout=12000)
        button(page, "确认保存文档").click()
        expect(page.locator(".novel-row").filter(has_text=ext.upper())).to_have_count(1, timeout=12000)
        print(ext, "preview + save passed")


def produce(page, folder, ffmpeg):
    page.locator("li").filter(has_text="站台").locator(".openstudio").click()
    button(page, "运行全部").click()
    button(page, "进入影视制作").click(timeout=20000)
    dialog = page.get_by_role("dialog", name="影视制作")
    expect(dialog.get_by_label("制作渠道")).to_have_value("mock")
    dialog.get_by_label("目标时长（秒）").fill("1")
    button(dialog, "创建视频任务").click()
    button(dialog, "生成 Mock 片段").click()
    expect(dialog.locator("video")).to_be_visible(timeout=30000)
    print("Mock analysis / script / shots / video passed")
    button(dialog, "打开素材库").click()
    library = page.get_by_role("dialog", name="媒体素材库")
    sample = folder / "试拍 文件.mp4"
    subprocess.run([ffmpeg, "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=96x64:r=24",
                    "-t", "1", "-c:v", "libx264", "-threads", "1", "-pix_fmt", "yuv420p", str(sample)], check=True)
    library.get_by_label("素材类别").select_option("clip")
    library.get_by_label("选择媒体文件").set_input_files(sample)
    button(library, "保存素材").click()
    expect(library.locator("video")).to_be_visible(timeout=15000)
    button(library, "关闭素材库").click()
    film = dialog.get_by_role("region", name="成片合成")
    select = film.get_by_label("选择完成片段")
    select.select_option(index=1)
    button(film, "加入成片").click()
    button(film, "合成 MP4").click()
    expect(film.get_by_text("已保存成片：", exact=False)).to_be_visible(timeout=60000)
    print("Asset import / MP4 assembly passed")


def check_saved(page, site, folder, ffmpeg):
    projects = page.request.get(site + "/api/projects").json()
    project = next(p["id"] for p in projects if p["name"] == "桌面验收")
    headers = {"X-Project-ID": project}
    url = site + "/api/projects/" + project
    novels = page.request.get(url + "/novel", headers=headers).json()
    assert {n["source_type"] for n in novels} == {"txt", "pdf", "docx"}
    media = page.request.get(url + "/media", headers=headers).json()
    film = next(m for m in media if m["kind"] == "film")
    assert any(m["kind"] == "clip" and m["origin"] != "mock" for m in media)
    data = page.request.get(url + "/media/" + film["id"] + "/content", headers=headers).body()
    assert hashlib.sha256(data).hexdigest() == film["sha256"]
    output = folder / "验收成片.mp4"
    output.write_bytes(data)
    subprocess.run([ffmpeg, "-v", "error", "-xerror", "-i", str(output), "-f", "null", "-"], check=True)
    print("MP4 export / full decode / SHA-256", film["sha256"])


def exercise(page, mode, directory, ffmpeg):
    page.set_default_timeout(10000)
    site = page.evaluate("location.origin")
    assert urlsplit(site).hostname == "127.0.0.1"
    page.goto(site)
    expect(page.get_by_text("后端已连接", exact=True)).to_be_visible()
    expect(page.get_by_text("创作工作台", exact=True)).to_be_visible()
    js = page.locator('script[type="module"]').get_attribute("src")
    assert page.request.get(site + js).headers["content-type"].startswith("text/javascript")
    assert page.request.get(site + "/api/health").json()["database"] == "ok"
    print("WebView2 / React / MIME / health passed", site)
    if mode == "new":
        page.route("**/api/health", lambda route: route.abort())
        button(page, "重新检测").click()
        expect(page.get_by_text("无法连接后端", exact=True)).to_be_visible()
        page.unroute("**/api/health")
        button(page, "重新检测").click()
        expect(page.get_by_text("后端已连接", exact=True)).to_be_visible()
        print("Health request interruption and recovery passed")
    if mode == "smoke":
        return
    if mode == "new":
        assert page.request.get(site + "/api/projects").json() == []
        writing(page)
    if mode == "produce":
        page.locator(".project-card").filter(has_text="桌面验收").click()
    if mode in ("new", "produce"):
        produce(page, directory, ffmpeg)
    check_saved(page, site, directory, ffmpeg)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("endpoint")
    parser.add_argument("mode", choices=("new", "produce", "restart", "smoke"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("ffmpeg", type=Path)
    args = parser.parse_args()
    assert urlsplit(args.endpoint).hostname == "127.0.0.1"
    args.directory.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.connect_over_cdp(args.endpoint)
        tab, = browser.contexts[0].pages
        errors = []
        tab.on("pageerror", lambda error: errors.append(error.name))
        exercise(tab, args.mode, args.directory, args.ffmpeg)
        assert errors == [], errors
