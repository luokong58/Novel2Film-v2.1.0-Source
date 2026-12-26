"""Version management on the production build with a real, disposable database."""

import hashlib
import sqlite3
from contextlib import closing

from playwright.sync_api import expect

from txt_e2e import choose, snapshot

V1 = "　序章 🌙\r\n旧城落雨。\n桥下\n旧船已走。\n河岸\n终章\r回声　"
V2 = V1.replace("旧城", "新城")
V3 = V2.replace("旧船已走。\n", "").replace("终章", "一盏灯亮了。\n终章")
NOTE = "改写开头"


def textarea(body):
    return body.replace("\r\n", "\n").replace("\r", "\n")


def state(db):
    with closing(sqlite3.connect(db)) as con:
        return snapshot(db) + (con.execute("SELECT * FROM novel_revisions ORDER BY version_id").fetchall(),)


def button(page, label):
    return page.get_by_role("button", name=label, exact=True)


def fit(page):
    for width in (320, 390, 768, 1024, 1440):
        page.set_viewport_size({"width": width, "height": 850})
        assert page.get_by_role("dialog").evaluate("el => el.scrollWidth <= el.clientWidth"), width
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width


def read(page, body):
    article = page.get_by_role("article", name="小说正文")
    expect(article).to_be_visible()
    assert article.text_content() == body


def inspect(page, number, body, origin):
    row = page.locator(".version-list button").filter(has=page.get_by_text(f"V{number}", exact=True))
    expect(row).to_contain_text(origin)
    row.click()
    expect(row).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".version-view h3")).to_have_text(f"V{number} · {origin}")
    expect(page.locator(".version-view time")).to_be_visible()
    expect(page.locator(".version-view")).to_contain_text(f"{len(body)} 字符")
    expect(page.locator(".version-hash code")).to_have_text(hashlib.sha256(body.encode()).hexdigest())
    article = page.get_by_role("article", name="历史正文")
    expect(article).to_be_visible()
    assert article.text_content() == body


def exercise_versions(page, db, site):
    project = page.request.post(site + "/api/projects", data={"name": "修订测试"})
    assert project.status == 201
    url = site + "/projects/" + project.json()["id"]
    page.goto(url)
    choose(page, V1.encode("utf-8-sig"), "桥边.txt")
    button(page, "确认导入").click()
    page.locator(".novel-row").click()
    read(page, V1)
    dialog = page.get_by_role("dialog")
    alert = dialog.get_by_role("alert")
    draft = page.get_by_label("编辑原文", exact=True)
    note = page.get_by_label("版本说明")
    save = button(page, "保存修改")
    original = state(db)
    button(page, "编辑原文").click()
    expect(draft).to_be_focused()
    expect(draft).to_have_value(textarea(V1))
    expect(save).to_be_disabled()
    draft.fill("  \n　")
    save.click()
    expect(alert).to_contain_text("不能全为空白")
    button(page, "取消修改").click()
    read(page, V1)
    assert state(db) == original

    other = page.context.new_page()
    try:
        other.goto(url)
        other.locator(".novel-row").click()
        button(other, "编辑原文").click()
        other.get_by_label("编辑原文", exact=True).fill("另一个标签页的草稿")
        button(page, "编辑原文").click()
        draft.fill(textarea(V2))
        note.fill(NOTE)
        expect(dialog.locator(".revision-heading")).to_contain_text(f"{len(V2)} 字符")
        fit(page)
        with closing(sqlite3.connect(db)) as con:
            con.execute("""CREATE TRIGGER reject_revision AFTER INSERT ON novel_revisions
                           BEGIN SELECT RAISE(FAIL, 'test failure'); END""")
            save.click()
            expect(alert).to_contain_text("数据库暂时不可用")
            expect(draft).to_have_value(textarea(V2))
            expect(note).to_have_value(NOTE)
            assert state(db) == original
            con.execute("DROP TRIGGER reject_revision")
        save.click()
        expect(dialog.get_by_role("status")).to_contain_text("已保存为 V2")
        read(page, V2)
        saved = state(db)
        button(other, "保存修改").click()
        expect(other.get_by_role("dialog").get_by_role("alert")).to_contain_text("当前版本已变化")
        expect(other.get_by_label("编辑原文", exact=True)).to_have_value("另一个标签页的草稿")
        button(other, "取消修改").click()
        assert state(db) == saved
    finally:
        other.close()

    button(page, "编辑原文").click()
    draft.fill(textarea(V3))
    save.click()
    expect(dialog.get_by_role("status")).to_contain_text("已保存为 V3")
    read(page, V3)
    saved = state(db)
    button(page, "历史版本").click()
    expect(page.locator(".version-list button")).to_have_count(3)
    inspect(page, 3, V3, "用户编辑")
    expect(button(page, "恢复此版本")).to_have_count(0)
    inspect(page, 2, V2, "用户编辑")
    expect(page.locator(".version-note")).to_contain_text(NOTE)
    inspect(page, 1, V1, "TXT 导入")
    fit(page)

    button(page, "版本对比").click()
    expect(page.locator(".diff-insert")).to_contain_text("一盏灯亮了。")
    expect(page.locator(".diff-delete")).to_contain_text("旧船已走。")
    expect(page.locator(".diff-replace .diff-old")).to_contain_text("旧城落雨。")
    expect(page.locator(".diff-replace .diff-new")).to_contain_text("新城落雨。")
    fit(page)
    button(page, "显示换行符").click()
    for symbol in ("⟨CRLF⟩", "⟨LF⟩", "⟨CR⟩"):
        expect(page.locator(".diff-text")).to_contain_text(symbol)
    button(page, "交换版本").click()
    expect(page.locator(".diff-insert")).to_contain_text("旧船已走。")
    page.get_by_label("对比起点").select_option(index=1)
    expect(page.locator(".diff-replace .diff-old")).to_contain_text("新城落雨。")
    expect(page.locator(".diff-insert")).to_have_count(0)
    page.get_by_label("对比终点").select_option(index=1)
    expect(dialog).to_contain_text("请选择两个不同的版本")
    button(page, "返回历史版本").click()
    button(page, "恢复此版本").click()
    expect(page.get_by_role("alertdialog")).to_contain_text("确认恢复 V1")
    expect(page.get_by_role("alertdialog")).to_contain_text("V4")
    button(page, "取消恢复").click()
    expect(page.get_by_role("alertdialog")).to_have_count(0)
    assert state(db) == saved
    button(page, "恢复此版本").click()
    button(page, "确认恢复").click()
    expect(dialog.get_by_role("status")).to_contain_text("已将 V1 恢复为 V4")
    read(page, V1)
    page.keyboard.press("Escape")
    expect(page.locator(".novel-row")).to_contain_text("V4")
    page.reload()
    expect(page.locator(".novel-row")).to_contain_text("V4")
    page.locator(".novel-row").click()
    read(page, V1)
    page.keyboard.press("Escape")
    return url


def check_versions_after_restart(page, db, url):
    saved = state(db)
    page.goto(url)
    expect(page.locator(".novel-row")).to_contain_text("V4")
    page.locator(".novel-row").click()
    read(page, V1)
    button(page, "历史版本").click()
    expect(page.locator(".version-list button")).to_have_count(4)
    inspect(page, 4, V1, "版本恢复")
    expect(page.locator(".version-note")).to_contain_text("恢复自 V1")
    inspect(page, 3, V3, "用户编辑")
    inspect(page, 2, V2, "用户编辑")
    inspect(page, 1, V1, "TXT 导入")
    button(page, "版本对比").click()
    expect(page.locator(".no-diff")).to_contain_text("两个版本正文完全一致")
    button(page, "返回历史版本").click()
    button(page, "返回正文").click()
    read(page, V1)
    page.keyboard.press("Escape")
    assert state(db) == saved


def check_mixed_breaks(page):
    # Normalizing a CR directly followed by an LF would collapse two paragraphs.
    choose(page, "甲\r删\n乙".encode("utf-8-sig"), "段落.txt")
    button(page, "确认导入").click()
    page.locator(".novel-row").filter(has_text="段落").click()
    button(page, "编辑原文").click()
    draft = page.get_by_label("编辑原文", exact=True)
    draft.fill("甲\n\n乙")
    expect(draft).to_have_value("甲\n\n乙")
    button(page, "保存修改").click()
    read(page, "甲\r\n\n乙")
    button(page, "历史版本").click()
    inspect(page, 1, "甲\r删\n乙", "TXT 导入")
    page.keyboard.press("Escape")
