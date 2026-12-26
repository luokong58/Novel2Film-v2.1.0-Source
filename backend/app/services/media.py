import hashlib
from app.domain.media import MediaAsset
from app.repositories import media as repo
from app.repositories.chapters import ChapterRepository
from app.services.chapters import ChapterError
from app.services.media_codec import inspect, PROJECT_LIMIT, IMAGE_KINDS, VIDEO_KINDS


def title_check(title):
    clean = title.strip()
    if not 1 <= len(clean) <= 100 or any(ord(c) < 32 or ord(c) == 127 for c in clean):
        raise ChapterError(422, "MEDIA_TITLE", "素材名称须为 1–100 个有效字符")
    return clean


def metadata(a):
    return {k: getattr(a, k) for k in ("id", "project_id", "title", "kind", "mime",
                                      "size", "sha256", "width", "height", "seconds",
                                      "has_audio", "origin", "details", "created_at")}


def insert_asset(session, project, kind, title, data, info, origin, details=None):
    """Caller owns a write transaction; bytes and metadata are committed together."""
    repo.check_project(session, project)
    count, size = repo.capacity(session, project)
    if count >= 200 or size + len(data) > PROJECT_LIMIT:
        raise ChapterError(413, "MEDIA_QUOTA", "项目素材限 200 项、512 MiB，请先备份和整理")
    asset = MediaAsset(project_id=project, kind=kind, title=title_check(title),
                       size=len(data), sha256=hashlib.sha256(data).hexdigest(),
                       origin=origin, details=details or {}, data=data, **info)
    session.add(asset)
    session.flush()
    return asset


def upload(session, project, kind, title, data):
    if kind not in IMAGE_KINDS + ("clip",):
        raise ChapterError(422, "MEDIA_KIND", "请选择参考图或视频片段类别")
    title = title_check(title)
    # Fail before invoking the decoder for nonexistent projects.
    with ChapterRepository(session).transaction(write=False):
        repo.check_project(session, project)
    info = inspect(data, kind)
    with ChapterRepository(session).transaction(write=True):
        return metadata(insert_asset(session, project, kind, title, data, info, "manual"))


def list_media(session, project):
    with ChapterRepository(session).transaction(write=False):
        return [metadata(a) for a in repo.list_assets(session, project)]


def read_media(session, project, asset):
    with ChapterRepository(session).transaction(write=False):
        row = repo.get_asset(session, project, asset)
        return metadata(row), row.data


def delete_media(session, project, asset):
    with ChapterRepository(session).transaction(write=True):
        row = repo.get_asset(session, project, asset)
        from app.repositories.video import asset_in_use
        if asset_in_use(session,project,asset):
            raise ChapterError(409,"ASSET_IN_USE","素材已被视频任务引用，为保留历史不能单独删除")
        session.delete(row)
