from sqlalchemy import select
from app.domain.run import Run
from app.domain.novel import NovelSource, NovelVersion
from app.repositories.chapters import ChapterRepository
from app.services.chapters import ChapterError


def snapshot(session, scope):
    p, n, v = scope
    repo = ChapterRepository(session)
    version = repo.version(p, n, v, body=True)
    if not version:
        raise ChapterError(404, "NOT_FOUND", "原文不存在")
    plan = repo.load(v)
    latest = {}
    rows = session.scalars(
        select(Run)
        .where(Run.version == v)
        .order_by(Run.id.desc())
        .execution_options(yield_per=10)
    )
    history = []
    for r in rows:
        if r.stage not in latest:
            latest[r.stage] = r
        if len(history) < 50:
            history.append(
                dict(
                    id=r.id,
                    stage=r.stage,
                    status=r.status,
                    channel=r.channel,
                    started=r.started,
                    style=r.style,
                    ended=r.ended,
                    parent=r.parent,
                    revision=r.revision,
                )
            )
        if len(history) >= 50 and len(latest) == 3:
            break
    return version, plan, latest, history


def document_identity(session, scope):
    """Read the title and version number using all three scope identifiers."""
    project, novel, version = scope
    return session.execute(
        select(NovelSource.title, NovelVersion.version_number)
        .join_from(NovelSource, NovelVersion)
        .where(NovelSource.project_id == project, NovelSource.id == novel, NovelVersion.id == version)
    ).one()
