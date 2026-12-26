"""Read-only production documents from an authoritative, scoped studio snapshot.

Exports never call a provider, mutate a run, or claim mock frames are generated video.
"""
import csv
import io
import re
from typing import Literal

from app.repositories.studio import document_identity
from app.pipeline.runner import state
from app.repositories.chapters import ChapterRepository
from app.services.chapters import ChapterError

ExportKind = Literal["analysis-md", "script-md", "storyboard-csv", "video-prompts"]
FORMATS = {
    "analysis-md": ("analysis", "analysis.md", "text/markdown"),
    "script-md": ("script", "screenplay.md", "text/markdown"),
    "storyboard-csv": ("shots", "storyboard.csv", "text/csv"),
    "video-prompts": ("shots", "video-prompts.txt", "text/plain"),
}
FIELDS = {
    "analysis": (
        ("summary", "摘要"), ("characters", "人物"), ("location", "地点"),
        ("world", "世界观"), ("relations", "关系"), ("event", "事件"),
        ("timeline", "时间线"), ("uncertainty", "待核实"),
    ),
    "script": (
        ("scene", "场次"), ("location", "地点"), ("characters", "人物"),
        ("action", "动作"), ("dialogue", "对白"), ("adaptation", "改编标记"),
    ),
    "shots": (
        ("shot", "镜号"), ("location", "地点"), ("characters", "人物"),
        ("framing", "景别"), ("angle", "机位"), ("movement", "运镜"),
        ("visual", "画面"), ("sound", "声音"), ("seconds", "时长（秒）"),
    ),
}


def as_text(value):
    return "、".join(value) if isinstance(value, list) else str(value)


def markdown(value):
    # Render arbitrary user/model text as text, not active HTML or Markdown formatting.
    value = as_text(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|~])", r"\\\1", value).replace("\r\n", "\n").replace("\r", "\n")


def quoted_markdown(value):
    return "\n".join("> " + line for line in markdown(value).split("\n"))


def spreadsheet_cell(value):
    """Guard spreadsheet formula prefixes, including leading spaces and controls."""
    if isinstance(value, int):
        return value
    value = as_text(value)
    if value.startswith(("\t", "\r", "\n")) or re.sub(r"^[\s\x00-\x1f\ufeff\u200b]+", "", value).startswith(
        ("=", "+", "-", "@", "＝", "＋", "－", "＠")
    ):
        return "'" + value
    return value


def build_document(session, scope, kind: ExportKind, expected: int, revision: int, include_source: bool):
    stage, filename, media_type = FORMATS[kind]
    repo = ChapterRepository(session)
    with repo.transaction(write=False):
        data = state(session, scope)
        if not data["current"] or data["expected"] != expected or data["revision"] != revision:
            raise ChapterError(409, "STALE", "稿件或运行记录已变化，请刷新后导出")
        row = data["stages"][stage]
        if row["status"] != "success" or not row["output"]:
            raise ChapterError(409, "NOT_READY", "请先完成对应阶段，过期结果不能作为制作成果导出")
        title, version = document_identity(session, scope)
    # SQLAlchemy transaction is closed before formatting. All values are from one snapshot.
    channel = row["channel"]
    origin = channel.get("name", "unknown")
    model = channel.get("model", "")
    notice = "Mock 规则演示，非真实 AI 生成" if origin == "mock" else "模型生成内容，待人工审阅"
    if channel.get("edited"):
        notice += "；含用户修订"
    metadata = {
        "小说": title, "原文版本": f"V{version}", "版本 UUID": str(scope[2]),
        "目录修订": revision, "运行 ID": row["id"], "渠道": origin, "模型": model,
        "来源说明": notice,
    }
    rows = row["output"]
    if kind == "storyboard-csv":
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\r\n")
        headers = list(metadata) + ["开始（秒）", "结束（秒）"] + [
            label for _, label in FIELDS[stage]
        ] + ["原文引用 UUID"]
        writer.writerow(headers + (["原文片段"] if include_source else []))
        elapsed = 0
        for item in rows:
            end = elapsed + item["seconds"]
            values = list(metadata.values()) + [elapsed, end] + [
                item[key] for key, _ in FIELDS[stage]
            ] + [item["ref"]]
            if include_source:
                values.append(data["sources"][item["ref"]])
            writer.writerow([spreadsheet_cell(x) for x in values])
            elapsed = end
        # BOM for Chinese CSV in desktop spreadsheet applications.
        return buffer.getvalue().encode("utf-8-sig"), filename, media_type

    if kind == "video-prompts":
        lines = [
            "Novel2Film · 视频制作提示词草稿",
            "供手动审阅后复制到可灵 / Seedance 等工具，非供应商 API 参数；未提交生成任务。",
            "声音与对白仅作后期制作参考。时长为分镜建议，不代表供应商支持规格。",
            "生成字段可能摘录原文，外发前检查版权、隐私与费用。",
            *[f"{k}：{v}" for k, v in metadata.items()],
        ]
        elapsed = 0
        for item in rows:
            end = elapsed + item["seconds"]
            lines.extend(["", f"=== {item['shot']} | {elapsed}–{end}s ===",
                          f"原文引用：{item['ref']}",
                          f"画面提示词：{item['visual']}",
                          f"地点：{item['location']}",
                          f"人物：{as_text(item['characters']) or '待确认'}",
                          f"景别：{item['framing']}；机位：{item['angle']}；运镜：{item['movement']}",
                          f"声音参考：{item['sound']}"])
            elapsed = end
        return ("\n".join(lines) + "\n").encode("utf-8"), filename, media_type

    heading = "小说理解" if stage == "analysis" else "分场剧本"
    lines = [f"# {heading}", ""]
    for key, value in metadata.items():
        lines.extend([f"**{key}**", f"> `{value}`" if key == "版本 UUID" else quoted_markdown(value), ""])
    for i, item in enumerate(rows, 1):
        lines.extend([f"## {'分析片段' if stage == 'analysis' else '场次'} {i}",
                      "", f"原文引用 UUID：`{item['ref']}`", ""])
        for key, label in FIELDS[stage]:
            lines.extend([f"**{label}**", quoted_markdown(item[key]), ""])
        if include_source:
            lines.extend(["**原文片段**", quoted_markdown(data["sources"][item["ref"]]), ""])
    return "\n".join(lines).encode("utf-8"), filename, media_type
