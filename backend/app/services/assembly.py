"""Create one immutable film from an explicitly ordered set of current clips."""
from pathlib import Path
from tempfile import TemporaryDirectory
from app.repositories.chapters import ChapterRepository
from app.repositories import video as repo, media as media_repo
from app.services.chapters import ChapterError
from app.services.media import insert_asset, metadata, title_check
from app.services.media_codec import MIME_EXT, VIDEO_LIMIT, input_args, inspect, local_command, require_tools
from app.services.video import active_run, scoped_state


def snapshot(session,scope,cmd,folder=None):
    data=scoped_state(session,scope,current=True)
    if cmd.run_id!=active_run(data) or cmd.revision!=data["revision"]:
        raise ChapterError(409,"STALE_SHOTS","分镜已变化，请刷新后再合成")
    manifest=[]
    duration=0.
    size=0
    for i,task_id in enumerate(cmd.task_ids):
        job=repo.get_task(session,scope,task_id)
        if job.run_id!=cmd.run_id or job.revision!=cmd.revision or job.status!="succeeded" or not job.output_id:
            raise ChapterError(409,"CLIP_STATE","仅当前分镜的已完成片段可用于合成")
        asset=media_repo.get_asset(session,scope[0],job.output_id)
        if asset.kind!="clip" or not asset.seconds:
            raise ChapterError(422,"CLIP_KIND","视频片段不可用")
        duration+=asset.seconds
        size+=asset.size
        if duration>180 or size>256*1024*1024:
            raise ChapterError(413,"ASSEMBLY_LIMIT","总片段时长最多 180 秒、文件合计最多 256 MiB")
        item=dict(task_id=str(job.id),asset_id=str(asset.id),sha256=asset.sha256,ref=str(job.ref),
                  ordinal=job.ordinal,seconds=asset.seconds,provider=job.provider,origin=asset.origin,
                  mime=asset.mime,has_audio=asset.has_audio)
        manifest.append(item)
        if folder is not None:
            (folder/f"input{i:02d}{MIME_EXT[asset.mime]}").write_bytes(asset.data)
    return manifest


def render(folder,manifest):
    total=sum(x["seconds"] for x in manifest)
    names=[]
    for i,item in enumerate(manifest):
        name=f"clip{i:02d}.mkv"
        source=folder/f"input{i:02d}{MIME_EXT[item['mime']]}"
        args=["ffmpeg","-nostdin","-v","error","-xerror","-threads","1",
              *input_args(source,item["mime"])]
        if not item["has_audio"]:
            args+=["-f","lavfi","-i","anullsrc=r=48000:cl=stereo"]
        args+=["-map","0:v:0","-map","0:a:0" if item["has_audio"] else "1:a:0",
               "-vf","scale=960:540:force_original_aspect_ratio=decrease,pad=960:540:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24,tpad=stop_mode=clone:stop_duration=1",
               "-af","aresample=48000,apad","-t",str(item["seconds"]),
               "-c:v","libx264","-bf","0","-preset","fast","-crf","23","-pix_fmt","yuv420p","-threads","1",
               "-c:a","pcm_s16le","-ar","48000","-ac","2",str(folder/name)]
        local_command(args,timeout=120)
        names.append(name)
    listing=folder/"concat.txt"
    listing.write_text("".join(f"file '{name}'\n" for name in names),encoding="ascii")
    output=folder/"film.mp4"
    # The concat demuxer treats '#' in an absolute list URL as a fragment.
    local_command(["ffmpeg","-nostdin","-v","error","-xerror","-protocol_whitelist","file,pipe",
                   "-f","concat","-safe","1","-i",listing.name,"-c:v","copy","-c:a","aac","-b:a","128k","-af","aresample=async=1:first_pts=0","-movflags","+faststart",output.name],
                  timeout=60, cwd=folder)
    if output.stat().st_size>VIDEO_LIMIT:
        raise ChapterError(413,"MEDIA_SIZE","成片超过 64 MiB，请减少片段")
    raw=output.read_bytes()
    info=inspect(raw,"film")
    if not info["has_audio"] or abs(info["seconds"]-total)>max(.3,len(manifest)*.1):
        raise ChapterError(422,"ASSEMBLY_DURATION","成片轨道或时长异常，未保存")
    return raw,info


def assemble(session,scope,cmd):
    title=title_check(cmd.title)
    if len(set(cmd.task_ids))!=len(cmd.task_ids):
        raise ChapterError(422,"ASSEMBLY_DUPLICATE","不能重复选择同一个视频任务")
    require_tools()
    trans=ChapterRepository(session)
    with TemporaryDirectory(prefix="n2f-film-") as temp:
        folder=Path(temp)
        with trans.transaction(write=False):
            manifest=snapshot(session,scope,cmd,folder)
        try:
            raw,info=render(folder,manifest)
        except OSError:
            raise ChapterError(422,"ASSEMBLY_IO","本地成片文件处理失败，未保存") from None
        with trans.transaction(write=True):
            if snapshot(session,scope,cmd)!=manifest:
                raise ChapterError(409,"CLIP_STATE","合成期间片段变化，未保存")
            details={"version_id":str(scope[2]),"novel_id":str(scope[1]),"run_id":cmd.run_id,
                     "revision":cmd.revision,"contains_mock":any(x["origin"]=="mock" for x in manifest),
                     "clips":manifest,"format":"960x540 / 24 fps / H.264 + AAC"}
            return metadata(insert_asset(session,scope[0],"film",title,raw,info,"assembly",details))
