"""Exercise version-bound chapter tools in the actual browser against SQLite."""

import sqlite3
from contextlib import closing
from uuid import UUID

from playwright.sync_api import expect

from txt_e2e import choose
from versions_e2e import button, fit, read, state

INTRO = "序章 归来\r\n潮水刚退。\r\n"
FIRST = "第一章 月台🌙𠮷\r\n　“你回来了。”\r"
REST = "灯亮了。\n" + "沿着长街走到尽头，听见远处的海潮。🌊\r\n" * 125
LAST = "Chapter II: The shore\n夜色正浓。　"
STORY = INTRO + FIRST + REST + LAST
EDIT = "未分章的修订稿 🌙\n不应沿用旧目录。"


def snapshot(db):
    with closing(sqlite3.connect(db)) as conn:
        return state(db) + tuple(conn.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall()
                                 for t in ("novel_outlines", "novel_chapters", "text_segments"))


def chapter_text(page, expected):
    article = page.get_by_role("article", name="章节正文")
    expect(article).to_be_visible()
    assert article.text_content() == expected


def open_history(page):
    button(page, "历史版本").click()
    page.locator(".version-list button").filter(has=page.get_by_text("V1", exact=True)).click()
    button(page, "查看章节").click()
    expect(page.locator(".chapter-top")).to_contain_text("原文 V1 · 历史只读")
    expect(button(page, "拆分章节")).to_have_count(0)
    expect(button(page, "重新识别")).to_have_count(0)


def exercise_chapters(page, db, site):
    pid = page.request.post(site + "/api/projects", data={"name": "按章阅读"}).json()["id"]
    url = site + "/projects/" + pid
    page.goto(url)
    choose(page, STORY.encode("utf-8-sig"), "潮汐.txt")
    button(page, "确认导入").click()
    page.locator(".novel-row").click()
    read(page, STORY)
    original = snapshot(db)
    button(page, "章节目录").click()
    rows = page.locator(".chapter-list button")
    expect(rows).to_have_count(3)
    chapter_text(page, INTRO)
    rows.last.click()
    chapter_text(page, LAST)
    expect(button(page, "合并下一章")).to_be_disabled()
    rows.nth(1).click()
    chapter_text(page, FIRST + REST)
    fit(page)
    page.locator(".chapter-ref summary").click()
    identifier = page.locator(".chapter-ref code").inner_text()
    assert UUID(identifier)
    select = page.get_by_label("阅读范围")
    select.select_option(index=1)
    segment = page.get_by_role("article", name="分段正文")
    expect(segment).to_be_visible()
    a = segment.text_content()
    expect(button(page, "上一段")).to_be_disabled()
    button(page, "下一段").click()
    expect(segment).to_be_visible()
    assert a + segment.text_content() == FIRST + REST
    expect(button(page, "下一段")).to_be_disabled()
    select.select_option(index=0)
    chapter_text(page, FIRST + REST)
    assert snapshot(db) == original

    button(page, "拆分章节").click()
    expect(button(page, "确认拆分")).to_be_disabled()
    box = page.get_by_label("选择拆分位置")
    box.click(position={"x": 63, "y": 61})
    caret = box.evaluate("e => e.selectionStart")
    # Check the conversion independently. DOM positions count UTF-16 units.
    prefix = box.input_value().encode("utf-16-le")[:caret * 2].decode("utf-16-le")
    assert "\n" in prefix and "𠮷" in prefix
    expect(page.get_by_label("前章字符数")).to_have_value(str(len(prefix) + 1))
    page.get_by_label("前章字符数").fill(str(FIRST.index("\n")))
    page.get_by_label("新章名称").fill("月下")
    expect(button(page, "确认拆分")).to_be_disabled()
    page.get_by_label("前章字符数").fill(str(len(FIRST)))
    expect(page.locator(".split-preview")).to_contain_text("灯亮了。")
    expect(page.locator(".split-position")).to_contain_text(f"原文偏移 {len(INTRO + FIRST)}")
    fit(page)
    button(page, "取消").click()
    assert snapshot(db) == original
    button(page, "拆分章节").click()
    page.get_by_label("前章字符数").fill(str(len(FIRST)))
    page.get_by_label("新章名称").fill("月下")
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("""CREATE TRIGGER stop_segment AFTER INSERT ON text_segments
                        BEGIN SELECT RAISE(FAIL, 'private'); END""")
        button(page, "确认拆分").click()
        expect(page.locator(".chapter-panel").get_by_role("alert")).to_contain_text("数据库暂时不可用")
        expect(page.get_by_label("新章名称")).to_have_value("月下")
        assert snapshot(db) == original
        conn.execute("DROP TRIGGER stop_segment")
    button(page, "确认拆分").click()
    expect(rows).to_have_count(4)
    chapter_text(page, REST)
    expect(rows.nth(2)).to_contain_text("月下")
    rows.nth(1).click()
    chapter_text(page, FIRST)
    button(page, "合并下一章").click()
    expect(page.locator(".chapter-form")).to_contain_text("月下")
    button(page, "取消").click()
    expect(rows).to_have_count(4)
    button(page, "合并下一章").click()
    button(page, "确认合并").click()
    expect(rows).to_have_count(3)
    chapter_text(page, FIRST + REST)
    expect(page.locator(".chapter-ref code")).to_have_text(identifier)
    button(page, "分段设置").click()
    page.get_by_label("每段最多字符数").fill("250")
    button(page, "应用分段").click()
    expect(page.locator(".chapter-success")).to_contain_text("已按新上限分段")
    assert select.locator("option").count() > 9
    select.select_option(index=1)
    expect(segment).to_be_visible()
    assert 0 < len(segment.text_content()) <= 250
    button(page, "改章名").click()
    page.get_by_label("章节名称").fill("等候")
    button(page, "保存章名").click()
    expect(rows.nth(1)).to_contain_text("等候")
    button(page, "重新识别").click()
    button(page, "取消").click()
    expect(rows.nth(1)).to_contain_text("等候")
    button(page, "重新识别").click()
    button(page, "确认重新识别").click()
    expect(rows.nth(1)).to_contain_text("第一章")
    rows.nth(1).click()
    button(page, "改章名").click()
    page.get_by_label("章节名称").fill("月台重逢")
    button(page, "保存章名").click()
    expect(rows.nth(1)).to_contain_text("月台重逢")
    assert state(db) == original[:4]
    button(page, "返回正文").click()
    read(page, STORY)
    page.reload()
    page.locator(".novel-row").click()
    button(page, "章节目录").click()
    expect(rows.nth(1)).to_contain_text("月台重逢")
    button(page, "返回正文").click()
    button(page, "编辑原文").click()
    page.get_by_label("编辑原文", exact=True).fill(EDIT)
    button(page, "保存修改").click()
    button(page, "章节目录").click()
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text("全文")
    chapter_text(page, EDIT)
    button(page, "返回正文").click()
    open_history(page)
    rows.nth(1).click()
    expect(rows.nth(1)).to_contain_text("月台重逢")
    chapter_text(page, FIRST + REST)
    fit(page)
    button(page, "返回历史版本").click()
    button(page, "恢复此版本").click()
    button(page, "确认恢复").click()
    read(page, STORY)
    button(page, "章节目录").click()
    expect(page.locator(".chapter-top")).to_contain_text("原文 V3")
    expect(rows.nth(1)).to_contain_text("第一章")
    rows.nth(1).click()
    chapter_text(page, FIRST + REST)
    assert page.locator(".chapter-ref code").text_content() != identifier
    page.keyboard.press("Escape")
    expect(page.locator(".novel-row")).to_contain_text("V3")
    return url, identifier


def chapters_after_restart(page, db, url, identifier):
    saved = snapshot(db)
    page.goto(url)
    page.locator(".novel-row").click()
    read(page, STORY)
    open_history(page)
    page.locator(".chapter-list button").nth(1).click()
    expect(page.locator(".chapter-heading")).to_contain_text("月台重逢")
    chapter_text(page, FIRST + REST)
    expect(page.locator(".chapter-ref code")).to_have_text(identifier)
    assert page.get_by_label("阅读范围").locator("option").count() > 9
    page.keyboard.press("Escape")
    assert saved == snapshot(db)


def exercise_legacy_and_conflict(page, db, site):
    pid = page.request.post(site + "/api/projects", data={"name": "旧版章节"}).json()["id"]
    url = site + "/projects/" + pid
    r = page.request.post(site + "/api/projects/" + pid + "/novel", headers={"X-Project-ID": pid},
                          data={"title": "旧稿", "content": STORY})
    assert r.status == 201
    # Only this disposable version is put in the 0.6.0 state of having no outline.
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("DELETE FROM novel_outlines WHERE version_id=?", (UUID(r.json()["version_id"]).hex,))
    before = snapshot(db)
    page.goto(url)
    page.locator(".novel-row").click()
    button(page, "章节目录").click()
    expect(button(page, "识别章节")).to_be_visible()
    assert snapshot(db) == before
    button(page, "识别章节").click()
    chapter_text(page, INTRO)
    assert state(db) == before[:4]
    other = page.context.new_page()
    try:
        other.goto(url)
        other.locator(".novel-row").click()
        button(other, "章节目录").click()
        chapter_text(other, INTRO)
        button(other, "改章名").click()
        other.get_by_label("章节名称").fill("另一个窗口的章名")
        button(page, "改章名").click()
        page.get_by_label("章节名称").fill("先保存的章名")
        button(page, "保存章名").click()
        expect(page.locator(".chapter-heading")).to_contain_text("先保存的章名")
        saved = snapshot(db)
        button(other, "保存章名").click()
        expect(other.locator(".chapter-panel").get_by_role("alert")).to_contain_text("目录已变化")
        expect(other.get_by_label("章节名称")).to_have_value("另一个窗口的章名")
        button(other, "重新加载目录").click()
        expect(other.locator(".chapter-heading")).to_contain_text("先保存的章名")
        assert snapshot(db) == saved
    finally:
        other.close()
    page.keyboard.press("Escape")
