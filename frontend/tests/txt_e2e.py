"""Real browser checks run by projects_e2e.py against its isolated project and database."""

import codecs
import hashlib
import sqlite3
from contextlib import closing

from playwright.sync_api import expect

NAME = "河畔 100% + 番外.TXT"
TEXT = "　潮声来自哪里？\r\n\r\n\t“远方。”🌙𠮷 e\u0301\n<script>throw Error('text')</script>\r末尾　 "
DATA = TEXT.encode("gb18030")


def choose(page, data=DATA, filename=NAME, *, replace=False):
    button = "重新选择" if replace else "上传 TXT"
    with page.expect_file_chooser() as picker:
        page.get_by_role("button", name=button, exact=True).click()
    picker.value.set_files({"name": filename, "mimeType": "text/plain", "buffer": data})


def snapshot(db):
    with closing(sqlite3.connect(db)) as con:
        return tuple(con.execute("SELECT * FROM " + table + " ORDER BY id").fetchall()
                     for table in ("projects", "novel_sources", "novel_versions"))


def check_txt(page, db):
    rows = page.locator(".novel-row").filter(has_text="TXT 导入")
    expect(rows).to_have_count(2)
    for row in rows.all():
        for part in ("河畔修订标题", "V1", f"{len(TEXT)} 字符"):
            expect(row).to_contain_text(part)
        row.click()
        dialog = page.get_by_role("dialog")
        expect(dialog).to_contain_text("TXT 导入")
        article = dialog.get_by_role("article", name="小说正文")
        expect(article).to_be_visible()
        assert article.text_content() == TEXT
        page.keyboard.press("Escape")
    with closing(sqlite3.connect(db)) as con:
        novels = con.execute("""
            SELECT s.id, v.id, v.content, v.character_count, v.content_hash
            FROM novel_sources s JOIN novel_versions v ON s.id = v.novel_source_id
            WHERE s.source_type = 'txt' AND v.version_number = 1 AND v.is_current = 1
        """).fetchall()
        assert len(novels) == 2
        assert novels[0][0] != novels[1][0] and novels[0][1] != novels[1][1]
        for novel in novels:
            assert novel[2:] == (TEXT, len(TEXT), hashlib.sha256(TEXT.encode()).hexdigest())


def exercise_txt(page, db):
    dialog = page.get_by_role("dialog")
    submit = dialog.get_by_role("button", name="确认导入")
    preview = dialog.get_by_role("article", name="正文预览")
    encoding = dialog.get_by_label("文件编码")
    title = dialog.get_by_label("小说名称")
    state = dialog.get_by_role("status")
    alert = dialog.get_by_role("alert")
    before = snapshot(db)
    held = []
    page.route("**/novel/txt/preview", lambda route: held.append(route))
    with page.expect_request("**/novel/txt/preview"):
        choose(page)
    expect(state).to_contain_text("正在读取")
    expect(submit).to_be_disabled()
    assert len(held) == 1
    held[0].continue_()
    page.unroute("**/novel/txt/preview")
    expect(dialog).to_contain_text(NAME)
    expect(dialog).to_contain_text(f"{len(DATA):,} 字节")
    expect(title).to_have_value(NAME[:-4])
    expect(title).to_be_focused()
    expect(state).to_contain_text("解析成功")
    expect(state).to_contain_text("GB18030")
    expect(dialog).to_contain_text("推测结果")
    expect(state).to_contain_text(f"{len(TEXT)} 字符")
    assert preview.text_content() == TEXT
    assert preview.locator("script").count() == 0
    for width in (320, 390, 768, 1024, 1440):
        page.set_viewport_size({"width": width, "height": 850})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth"), width
        expect(submit).to_be_visible()
    dialog.get_by_role("button", name="取消").click()
    expect(dialog).not_to_be_visible()
    assert snapshot(db) == before

    for raw, needle, filename in (
        (b"%PDF-1.7", "其他文件格式", "fake.txt"),
        (b"content", "只支持 .txt", "book.docx"),
        (b"", "文件为空", "empty.txt"),
        (b"A" * (4 * 1024 * 1024 + 1), "4 MiB", "large.txt"),
        (b"\xff\x80\xff", "切换编码", "bad.txt"),
    ):
        choose(page, raw, filename)
        expect(alert).to_contain_text(needle)
        expect(submit).to_be_disabled()
        expect(preview).not_to_be_visible()
        page.keyboard.press("Escape")

    # No BOM and no ASCII marker. The user can choose a byte order even if
    # automatic detection fails or produces a plausible alternative.
    choose(page, "春天".encode("utf-16-be"))
    expect(state).to_contain_text("推测结果，请核对")
    expect(dialog).to_contain_text("文件无 BOM")
    assert snapshot(db) == before
    encoding.select_option("utf-16-be")
    expect(state).to_contain_text("UTF-16 BE")
    expect(state).not_to_contain_text("推测结果")
    assert preview.text_content() == "春天"
    for raw, label, text in (
        (TEXT.encode(), "UTF-8", TEXT),
        (codecs.BOM_UTF8 + TEXT.encode(), "UTF-8 BOM", TEXT),
        ("晚风从山上来。".encode("gbk"), "GBK", "晚风从山上来。"),
        (codecs.BOM_UTF16_LE + TEXT.encode("utf-16-le"), "UTF-16 LE BOM", TEXT),
        (codecs.BOM_UTF16_BE + TEXT.encode("utf-16-be"), "UTF-16 BE BOM", TEXT),
    ):
        choose(page, raw, replace=True)
        expect(state).to_contain_text(label)
        assert preview.text_content() == text
    encoding.select_option("gbk")
    expect(alert).to_contain_text("冲突")
    expect(preview).not_to_be_visible()
    expect(submit).to_be_disabled()
    choose(page, replace=True)
    expect(state).to_contain_text("GB18030")
    expect(encoding).to_have_value("auto")
    assert snapshot(db) == before
    title.fill("　")
    submit.click()
    expect(alert).to_contain_text("小说名称")
    title.fill("河畔修订标题")
    with closing(sqlite3.connect(db)) as con:
        con.execute("""CREATE TRIGGER block_txt AFTER INSERT ON novel_versions
                       BEGIN SELECT RAISE(FAIL, 'test failure'); END""")
        submit.click()
        expect(alert).to_contain_text("数据库暂时不可用")
        expect(title).to_have_value("河畔修订标题")
        assert preview.text_content() == TEXT and snapshot(db) == before
        con.execute("DROP TRIGGER block_txt")
    submit.click()
    expect(dialog).not_to_be_visible()
    rows = page.locator(".novel-row").filter(has_text="TXT 导入")
    expect(rows).to_have_count(1)
    choose(page)
    expect(state).to_contain_text("GB18030")
    title.fill("河畔修订标题")
    submit.click()
    expect(rows).to_have_count(2)
    page.reload()
    check_txt(page, db)

    # Leave a pending preview across a real Uvicorn process restart.
    choose(page)
    expect(state).to_contain_text("GB18030")


def after_restart(page, db):
    dialog = page.get_by_role("dialog")
    dialog.get_by_role("button", name="确认导入").click()
    expect(dialog.get_by_role("alert")).to_contain_text("预览已失效")
    assert dialog.get_by_role("article", name="正文预览").text_content() == TEXT
    dialog.get_by_role("button", name="重新预览").click()
    expect(dialog.get_by_role("status")).to_contain_text("解析成功")
    dialog.get_by_role("button", name="取消").click()
    page.reload()
    check_txt(page, db)
