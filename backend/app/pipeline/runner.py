from typing import Literal
from pydantic import BaseModel, Field, ConfigDict
from app.domain.run import Run
from app.domain.project import utc_now
from app.repositories.studio import snapshot
from app.repositories.chapters import ChapterRepository
from app.services.chapters import ChapterError
from app.providers.text import choose
from app.pipeline.story import create, validate, models


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stage: Literal["analysis", "script", "shots"]
    provider: str = "mock"
    consent: bool = Field(False, strict=True)
    style: str = Field(default="电影感", max_length=150)
    expected: int
    revision: int
    edit: list[dict] | None = None


def state(session, scope):
    version, plan, latest, history = snapshot(session, scope)
    stages = {}
    parent = 0
    for key in models:
        row = latest.get(key)
        status = (
            "pending"
            if not row
            else "stale"
            if row.revision != plan.revision or row.parent != parent
            else row.status
        )
        stages[key] = dict(
            status=status,
            output=row.output if row else [],
            channel=row.channel if row else {},
            id=row.id if row else 0,
            parent=parent,
        )
        parent = row.id if status == "success" else -1
    return dict(
        stages=stages,
        history=history,
        expected=history[0]["id"] if history else 0,
        revision=plan.revision,
        current=version["is_current"],
        sources={
            str(s.id): version["content"][s.start : s.end]
            for c in plan.chapters
            for s in c.segments
        },
    )


def execute(session, scope, cmd):
    repo = ChapterRepository(session)
    with repo.transaction(write=True):
        d = state(session, scope)
        k = cmd.stage
        stage = d["stages"][k]
        if (
            not d["current"]
            or cmd.expected != d["expected"]
            or cmd.revision != d["revision"]
        ):
            raise ChapterError(409, "STALE", "稿件或运行记录已变化，请刷新")
        if not d["revision"] or stage["parent"] == -1:
            raise ChapterError(409, "ORDER", "请先生成章节并完成上游阶段")
        sources = d["sources"]
        if len(sources) > 80 or sum(map(len, sources.values())) > 30000:
            raise ChapterError(
                422, "SIZE", "当前工作台限 80 段、3 万字符，请先选用短篇"
            )
        previous = next(
            (
                s["output"]
                for s in d["stages"].values()
                if s["id"] == stage["parent"] and stage["parent"]
            ),
            [],
        )
        if cmd.edit is not None:
            if stage["status"] != "success":
                raise ChapterError(409, "STALE", "请先生成有效结果")
            try:
                result = validate(k, sources, cmd.edit)
            except ValueError:
                raise ChapterError(
                    422, "SCHEMA", "字段、顺序或原文引用不正确"
                ) from None
            channel = {**stage["channel"], "edited": True}
        else:
            channel = choose(
                cmd.provider, cmd.consent, k, sum(map(len, sources.values()))
            )
        row = Run(
            version=scope[2],
            revision=d["revision"],
            stage=k,
            parent=stage["parent"],
            style=cmd.style,
            channel=channel,
            status="running",
        )
        session.add(row)
        session.flush()
        run_id = row.id
    try:
        if cmd.edit is None:
            result = create(k, channel, sources, previous, cmd.style)
        status = "success"
    except Exception as exc:
        channel = dict(
            channel,
            failure="输出格式、来源或上下文长度不符合要求"
            if isinstance(exc, ValueError)
            else "模型请求失败，请核对连接、权限和模型标识",
        )
        status = "failed"
        result = []
    with repo.transaction(write=True):
        now = state(session, scope)
        session.refresh(row)
        if (
            not now["current"]
            or now["revision"] != cmd.revision
            or now["expected"] != run_id
        ):
            status = "stale"
        row.channel = channel
        row.status = status
        row.output = result
        row.ended = utc_now().isoformat()
    with repo.transaction(write=False):
        return state(session, scope)
