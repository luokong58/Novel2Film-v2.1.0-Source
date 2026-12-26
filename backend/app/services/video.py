from sqlalchemy.exc import SQLAlchemyError
from app.domain.video import VideoTask
from app.domain.project import utc_now
from app.pipeline.runner import state
from app.repositories import video as repo, media as media_repo
from app.repositories.chapters import ChapterRepository
from app.services.chapters import ChapterError
from app.services.media import insert_asset
from app.services.media_codec import IMAGE_KINDS, require_tools
from app.services.mock_video import render
from app.providers import video as remote


def active_run(data):
    row = data["stages"]["shots"]
    return row["id"] if data["current"] and row["status"] == "success" else 0


def serialize(job, data):
    result = {k: getattr(job, k) for k in ("id","project_id","version_id","run_id","revision","ref","ordinal",
        "shot","prompt","seconds","provider","model","status","error","remote_id","reference_id",
        "reference_snapshot","output_id","created_at","updated_at")}
    result["stale"] = active_run(data) != job.run_id or data["revision"] != job.revision
    return result


def scoped_state(session, scope, job=None, current=False):
    data = state(session, scope)
    if current and (not active_run(data) or (job and (job.run_id != active_run(data) or job.revision != data["revision"]))):
        raise ChapterError(409, "STALE_SHOTS", "分镜已过期，请先完成当前分镜；旧任务保留供核查")
    return data


def list_jobs(session, scope):
    with ChapterRepository(session).transaction(write=False):
        data = scoped_state(session, scope)
        return {"run_id":active_run(data),"jobs":[serialize(j,data) for j in repo.list_tasks(session,scope)]}


def create_job(session, scope, cmd):
    with ChapterRepository(session).transaction(write=True):
        data = scoped_state(session, scope, current=True)
        if cmd.run_id != active_run(data) or cmd.revision != data["revision"]:
            raise ChapterError(409,"STALE_SHOTS","分镜已变化，请刷新后创建任务")
        shot = next(((i,s) for i,s in enumerate(data["stages"]["shots"]["output"],1)
                     if s["ref"] == str(cmd.ref)),None)
        if shot is None:
            raise ChapterError(404,"SHOT_NOT_FOUND","当前分镜不存在该引用")
        if len(repo.list_tasks(session,scope)) >= 200:
            raise ChapterError(413,"TASK_LIMIT","每个小说版本最多 200 条视频任务")
        ref = None
        if cmd.reference_id:
            a = media_repo.get_asset(session,scope[0],cmd.reference_id)
            if a.kind not in IMAGE_KINDS:
                raise ChapterError(422,"REFERENCE_KIND","参考素材必须为图片")
            ref = {"title":a.title,"sha256":a.sha256}
        model = "Local Mock" if cmd.provider=="mock" else "手工制作"
        if cmd.provider in remote.REMOTE:
            model = remote.check(cmd.provider,cmd.seconds,cmd.reference_id)["model"]
        job = VideoTask(project_id=scope[0],version_id=scope[2],run_id=cmd.run_id,revision=cmd.revision,
                        ref=cmd.ref,ordinal=shot[0],shot=shot[1],prompt=cmd.prompt,seconds=cmd.seconds,
                        provider=cmd.provider,model=model,
                        reference_id=cmd.reference_id,reference_snapshot=ref,status="draft")
        session.add(job)
        session.flush()
        return serialize(job,data)


def start_job(session,scope,task_id,cmd):
    trans=ChapterRepository(session)
    with trans.transaction(write=False):
        scoped_state(session,scope)
        provider=repo.get_task(session,scope,task_id).provider
    if provider in remote.REMOTE:
        return start_remote(session,scope,task_id,cmd)
    reference=None
    with trans.transaction(write=True):
        data=scoped_state(session,scope)
        job=repo.get_task(session,scope,task_id)
        scoped_state(session,scope,job,current=True)
        if job.status!="draft":
            raise ChapterError(409,"TASK_STATE","任务已启动或结束，不能重复执行；需新建任务")
        if job.provider != "mock":
            job.status="awaiting_import"
            job.updated_at=utc_now()
            return serialize(job,data)
        require_tools()
        if job.reference_id:
            asset=media_repo.get_asset(session,scope[0],job.reference_id)
            reference=(asset.mime,asset.data)
        job.status="running"
        job.updated_at=utc_now()
        seconds=job.seconds
    # Never hold a write lock during FFmpeg. On restart a running task requires
    # explicit abandonment after the processing window; no duplicate charge/retry.
    try:
        output, info=render(seconds,reference)
        failure=None
    except (ChapterError,OSError) as exc:
        failure=str(exc) if isinstance(exc,ChapterError) else "本地媒体处理失败"
    try:
        with trans.transaction(write=True):
            data=scoped_state(session,scope)
            job=repo.get_task(session,scope,task_id)
            session.refresh(job)
            if job.status!="running":
                raise ChapterError(409,"TASK_STATE","任务状态已变化")
            if failure:
                job.status="failed"
                job.error=failure
            else:
                asset=insert_asset(session,scope[0],"clip",f"Mock 镜头 {job.ordinal:03d}",output,info,
                                   "mock",{"task_id":str(job.id),"run_id":job.run_id,"ref":str(job.ref)})
                job.output_id=asset.id
                job.status="succeeded"
            job.updated_at=utc_now()
            return serialize(job,data)
    except (SQLAlchemyError,ChapterError) as exc:
        # If persisting the finished bytes fails, roll back the blob and mark the
        # existing attempt failed in a separate transaction if storage is available.
        with trans.transaction(write=True):
            data=scoped_state(session,scope)
            job=repo.get_task(session,scope,task_id)
            session.refresh(job)
            if job.status != "running":
                raise
            job.status="failed"
            job.error=str(exc) if isinstance(exc,ChapterError) else "素材写入失败，片段未保存"
            job.updated_at=utc_now()
            return serialize(job,data)


def attach_clip(session,scope,task_id,asset_id):
    with ChapterRepository(session).transaction(write=True):
        data=scoped_state(session,scope)
        job=repo.get_task(session,scope,task_id)
        scoped_state(session,scope,job,current=True)
        if job.status not in ("awaiting_import","remote_ready"):
            raise ChapterError(409,"TASK_STATE","仅等待导入的任务可关联本地片段")
        asset=media_repo.get_asset(session,scope[0],asset_id)
        if asset.kind!="clip" or asset.origin!="manual":
            raise ChapterError(422,"CLIP_KIND","请选择手工导入的视频片段，不能将 Mock 冒充外部结果")
        job.status="succeeded"
        job.output_id=asset.id
        job.updated_at=utc_now()
        return serialize(job,data)


def abandon(session,scope,task_id):
    with ChapterRepository(session).transaction(write=True):
        data=scoped_state(session,scope)
        job=repo.get_task(session,scope,task_id)
        if job.status=="running" and (utc_now()-job.updated_at).total_seconds()<180:
            raise ChapterError(409,"TASK_STATE","任务正在处理，若程序异常退出，请等待 3 分钟后停止本地跟踪")
        if job.status not in ("draft","awaiting_import","running","unknown","remote_queued","remote_running","remote_ready"):
            raise ChapterError(409,"TASK_STATE","任务已结束，不能取消")
        job.status="canceled" if job.provider in ("mock","manual-kling","manual-seedance") else "abandoned"
        job.error="已停止本地跟踪；外部平台上的任务不会被自动取消"
        job.updated_at=utc_now()
        return serialize(job,data)


def start_remote(session,scope,task_id,cmd):
    tx=ChapterRepository(session)
    with tx.transaction(write=True):
        data=scoped_state(session,scope)
        job=repo.get_task(session,scope,task_id)
        scoped_state(session,scope,job,current=True)
        if job.status!="draft":
            raise ChapterError(409,"TASK_STATE","此任务已提交或结束，禁止重复提交")
        if not cmd.consent:
            raise ChapterError(409,"CONSENT","须显式确认本次提示词外发及可能的费用")
        remote.check(job.provider,job.seconds,job.reference_id,job.model)
        name,model,prompt,secs=job.provider,job.model,job.prompt,job.seconds
        job.status="running"
        job.updated_at=utc_now()
    # One network submission only. No retry on any ambiguous result.
    try:
        rid,status,url=remote.submit(name,model,task_id,prompt,secs)
        reason="供应商报告生成失败，请检查平台详情" if status=="failed" else None
    except remote.ProviderFault as exc:
        rid,status,url,reason=None,"unknown",None,str(exc)
    with tx.transaction(write=True):
        data=scoped_state(session,scope)
        job=repo.get_task(session,scope,task_id)
        session.refresh(job)
        if job.status!="running":
            raise ChapterError(409,"TASK_STATE","任务状态变化，请到平台核对")
        job.remote_id=rid
        job.status=status
        job.error=reason
        job.updated_at=utc_now()
        return {**serialize(job,data),"result_url":url}


def poll_remote(session,scope,task_id):
    tx=ChapterRepository(session)
    with tx.transaction(write=False):
        data=scoped_state(session,scope)
        job=repo.get_task(session,scope,task_id)
        if job.provider not in remote.REMOTE or job.status not in ("remote_queued","remote_running","remote_ready","unknown","running"):
            raise ChapterError(409,"TASK_STATE","当前任务无法查询供应商")
        if job.status=="running" and (utc_now()-job.updated_at).total_seconds()<180:
            raise ChapterError(409,"TASK_STATE","提交正在处理，稍后查询")
        if job.provider=="seedance" and not job.remote_id:
            raise ChapterError(409,"UNKNOWN_REMOTE","没有平台任务号，请到平台核对费用；不要重复提交")
        remote.check(job.provider,job.seconds,job.reference_id,job.model)
        name,rid,stamp=job.provider,job.remote_id,job.updated_at
    try:
        remote_id,status,url=remote.poll(name,rid,task_id)
    except remote.ProviderFault:
        raise ChapterError(502,"VIDEO_QUERY","平台查询失败，任务状态保持不变，请稍后核对") from None
    with tx.transaction(write=True):
        data=scoped_state(session,scope)
        job=repo.get_task(session,scope,task_id)
        session.refresh(job)
        if job.updated_at!=stamp:
            raise ChapterError(409,"TASK_STATE","任务状态刚刚更新，请刷新")
        job.remote_id=remote_id
        job.status=status
        job.error="供应商报告生成失败，请检查平台详情" if status=="failed" else None
        job.updated_at=utc_now()
        return {**serialize(job,data),"result_url":url}


def project_tasks(session,project,offset):
    with ChapterRepository(session).transaction(write=False):
        media_repo.check_project(session,project)
        rows=repo.project_tasks(session,project,offset,101)
        return {"more":len(rows)>100,"jobs":[dict(id=j.id,novel_id=n,version_id=j.version_id,version_number=v,
            title=t,ordinal=j.ordinal,provider=j.provider,status=j.status,remote_id=j.remote_id,created_at=j.created_at)
            for j,n,v,t in rows[:100]]}
