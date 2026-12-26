from sqlalchemy import select, func, or_
from app.domain.video import VideoTask
from app.services.chapters import ChapterError


def list_tasks(session, scope):
    p, _, v = scope
    return list(session.scalars(select(VideoTask).where(VideoTask.project_id == p, VideoTask.version_id == v)
                                .order_by(VideoTask.created_at.desc(), VideoTask.id)))


def get_task(session, scope, task_id):
    p, _, v = scope
    row = session.scalar(select(VideoTask).where(VideoTask.id == task_id, VideoTask.project_id == p,
                                                 VideoTask.version_id == v))
    if row is None:
        raise ChapterError(404, "TASK_NOT_FOUND", "当前小说版本找不到视频任务")
    return row


def asset_in_use(session, project, asset):
    return session.scalar(select(func.count()).select_from(VideoTask).where(
        VideoTask.project_id == project, or_(VideoTask.reference_id == asset, VideoTask.output_id == asset))) > 0


def project_tasks(session,project,offset=0,limit=100):
    from app.domain.novel import NovelSource, NovelVersion
    return session.execute(select(VideoTask,NovelVersion.novel_source_id,NovelVersion.version_number,NovelSource.title)
        .join(NovelVersion,VideoTask.version_id==NovelVersion.id)
        .join(NovelSource,NovelVersion.novel_source_id==NovelSource.id)
        .where(VideoTask.project_id==project,NovelSource.project_id==project)
        .order_by(VideoTask.created_at.desc(),VideoTask.id).offset(offset).limit(limit)).all()
