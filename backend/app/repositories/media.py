from sqlalchemy import select, func
from app.domain.media import MediaAsset
from app.domain.project import Project
from app.services.chapters import ChapterError


def check_project(session, project):
    if session.get(Project, project) is None:
        raise ChapterError(404, "PROJECT_NOT_FOUND", "项目不存在")


def list_assets(session, project):
    check_project(session, project)
    return list(session.scalars(select(MediaAsset).where(MediaAsset.project_id == project)
                                .order_by(MediaAsset.created_at.desc(), MediaAsset.id)))


def get_asset(session, project, asset):
    result = session.scalar(select(MediaAsset).where(MediaAsset.id == asset, MediaAsset.project_id == project))
    if result is None:
        raise ChapterError(404, "MEDIA_NOT_FOUND", "当前项目找不到素材")
    return result


def capacity(session, project):
    return session.execute(select(func.count(MediaAsset.id), func.coalesce(func.sum(MediaAsset.size), 0))
                           .where(MediaAsset.project_id == project)).one()
