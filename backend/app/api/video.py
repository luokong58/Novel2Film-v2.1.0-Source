from uuid import UUID
from fastapi import APIRouter, Response
from app.api.novels import Scope
from app.api.session import DbSession
from app.schemas.video import TaskCreate, RunTask, AttachClip
from app.services import video
from app.providers.video import profile, REMOTE

router=APIRouter(tags=["Video tasks"])
path="/novel/{novel_id}/versions/{version_id}/video-tasks"


@router.get(path)
def list_jobs(project: Scope, novel_id: UUID, version_id: UUID, session: DbSession,response: Response):
    response.headers["Cache-Control"]="no-store"
    return video.list_jobs(session,(project,novel_id,version_id))


@router.post(path,status_code=201)
def create(project: Scope, novel_id: UUID, version_id: UUID, session: DbSession, command: TaskCreate):
    return video.create_job(session,(project,novel_id,version_id),command)


@router.post(path+"/{task_id}/run")
def run(project: Scope, novel_id: UUID, version_id: UUID, task_id: UUID, session: DbSession, command: RunTask):
    return video.start_job(session,(project,novel_id,version_id),task_id,command)


@router.post(path+"/{task_id}/attach")
def attach(project: Scope, novel_id: UUID, version_id: UUID, task_id: UUID, session: DbSession, command: AttachClip):
    return video.attach_clip(session,(project,novel_id,version_id),task_id,command.asset_id)


@router.post(path+"/{task_id}/abandon")
def abandon(project: Scope, novel_id: UUID, version_id: UUID, task_id: UUID, session: DbSession):
    return video.abandon(session,(project,novel_id,version_id),task_id)


@router.get("/settings/video-providers")
def providers(response: Response):
    response.headers["Cache-Control"]="no-store"
    return [profile(name) for name in REMOTE]


@router.post(path+"/{task_id}/poll")
def poll(project: Scope, novel_id: UUID, version_id: UUID, task_id: UUID, session: DbSession, response: Response):
    response.headers["Cache-Control"]="no-store"
    return video.poll_remote(session,(project,novel_id,version_id),task_id)


from app.schemas.video import AssemblyCreate
from app.services.assembly import assemble


@router.post(path+"/assemble",status_code=201)
def assemble_film(project: Scope, novel_id: UUID, version_id: UUID, session: DbSession, command: AssemblyCreate):
    return assemble(session,(project,novel_id,version_id),command)


from fastapi import Query


@router.get("/projects/{project_id}/video-tasks")
def project_jobs(project:Scope, project_id:UUID, session:DbSession, offset:int=Query(0,ge=0,le=100000)):
    if project!=project_id:
        from app.services.chapters import ChapterError
        raise ChapterError(404,"PROJECT_NOT_FOUND","当前项目不存在")
    return video.project_tasks(session,project_id,offset)
