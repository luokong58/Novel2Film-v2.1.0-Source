import { useState } from 'react'
import { localRequest } from '../api/media'
import { videoLabels } from '../api/video'
type Job={id:string;novel_id:string;version_id:string;version_number:number;title:string;ordinal:number;provider:string;status:string;remote_id:string|null}
export function ProjectVideoTasks({project}:{project:string}) {
  const [data,setData]=useState<{more:boolean;jobs:Job[]}>()
  const [offset,setOffset]=useState(0)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  async function load(start=offset) {
    setBusy(true);setError('')
    try {setData(await localRequest(project,'/api/projects/'+project+'/video-tasks?offset='+start));setOffset(start)}
    catch(e){setError(String(e))}
    finally{setBusy(false)}
  }
  async function stop(j:Job) {
    if(!confirm('停止本地跟踪？不会取消平台任务，也不会退还费用。'))return
    setBusy(true);setError('')
    try {await localRequest(project,'/api/novel/'+j.novel_id+'/versions/'+j.version_id+'/video-tasks/'+j.id+'/abandon',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});await load()}
    catch(e){setError(String(e))}
    finally{setBusy(false)}
  }
  return <details onToggle={e=>{if(e.currentTarget.open&&!data&&!busy)void load(0)}}><summary>项目全部视频任务（含历史原文版本）</summary>
    <button className="secondary" onClick={()=>void load(0)} disabled={busy}>刷新项目任务</button>
    {error&&<p role="alert">{error}</p>}
    <div className="media-list">{data?.jobs.map(j=><div className="media-row" key={j.id}><strong>{j.title} · V{j.version_number} · 镜头 {j.ordinal}</strong><small>{j.provider} · {videoLabels[j.status]||j.status}{j.remote_id?' · '+j.remote_id:''}</small>
      {['draft','awaiting_import','running','unknown','remote_queued','remote_running','remote_ready'].includes(j.status)&&<button className="danger-outline" disabled={busy} onClick={()=>void stop(j)}>停止本地跟踪</button>}</div>)}
      {data&&!data.jobs.length&&<p>暂无任务</p>}</div>
    <div className="media-actions"><button disabled={busy||offset===0} onClick={()=>void load(Math.max(0,offset-100))}>上一页</button><button disabled={busy||!data?.more} onClick={()=>void load(offset+100)}>下一页</button></div>
  </details>
}
