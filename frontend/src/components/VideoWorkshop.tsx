import { useEffect, useRef, useState } from 'react'
import type { NovelSummary } from '../types'
import { downloadBlob, type StudioData, type Item } from '../api/studio'
import { capabilities, listMedia, mediaLabels, type MediaAsset } from '../api/media'
import { videoLabels, videoRequest, videoProviders, type RemoteVideoProvider, type VideoProvider, type VideoState, type VideoTask } from '../api/video'
import { AssetPreview, MediaLibrary } from './MediaLibrary'
import { FilmAssembly } from './FilmAssembly'
import './media.css'

function shotPrompt(s:Item) {
  return [s.visual, '场景：'+s.location, '人物：'+(Array.isArray(s.characters)?s.characters.join('、'):s.characters),
    '景别：'+s.framing+'；机位：'+s.angle+'；运镜：'+s.movement,'声音参考：'+s.sound].join('\n').slice(0,8000)
}
const providerLabels:Record<VideoProvider,string> = {
  mock:'本地 Mock · 无费用', 'manual-kling':'可灵 · 手工制作', 'manual-seedance':'Seedance · 手工制作', kling:'可灵 · 云端文生视频', seedance:'Seedance · 云端文生视频',
}
export function VideoWorkshop({novel,data,close}:{novel:NovelSummary;data:StudioData;close:()=>void}) {
  const modal=useRef<HTMLDialogElement>(null)
  const shots=data.stages.shots.output
  const [state,setState]=useState<VideoState>({run_id:0,jobs:[]})
  const [assets,setAssets]=useState<MediaAsset[]>([])
  const [provider,setProvider]=useState<VideoProvider>('mock')
  const [index,setIndex]=useState(0)
  const [prompt,setPrompt]=useState(shots.length?shotPrompt(shots[0]):'')
  const [seconds,setSeconds]=useState(shots.length?String(shots[0].seconds):'4')
  const [reference,setReference]=useState('')
  const [selected,pick]=useState<string>()
  const [attach,setAttach]=useState('')
  const [library,setLibrary]=useState(false)
  const [ready,setReady]=useState(false)
  const [providers,setProviders]=useState<RemoteVideoProvider[]>([])
  const [result,setResult]=useState<{id:string;url:string}>()
  const remote=(p:VideoProvider)=>p==='kling'||p==='seedance'
  const selectedProvider=providers.find(p=>p.name===provider)
  const [busy,setBusy]=useState(true)
  const [error,setError]=useState('')
  const [message,setMessage]=useState('')
  const current=state.jobs.find(j=>j.id===selected)
  const currentAsset=assets.find(a=>a.id===current?.output_id)
  async function refresh() {
    setBusy(true);setError('')
    try {
      const [s,a,c,p]=await Promise.all([videoRequest<VideoState>(novel),listMedia(novel.project_id),capabilities(novel.project_id),videoProviders(novel)])
      setState(s);setAssets(a);setReady(c.ffmpeg);setProviders(p)
    } catch(e) {setError(String(e))}
    finally {setBusy(false)}
  }
  useEffect(()=>{modal.current?.showModal();void refresh()},[])
  async function perform(action:()=>Promise<VideoTask>,success:string) {
    setBusy(true);setError('');setMessage('')
    try {const job=await action();pick(job.id);if(job.result_url)setResult({id:job.id,url:job.result_url});await refresh();setMessage(job.error||success)}
    catch(e) {setError(String(e))}
    finally {setBusy(false)}
  }
  function create() {
    const shot=shots[index]
    if (!shot) return
    void perform(()=>videoRequest<VideoTask>(novel,'',{run_id:data.stages.shots.id,revision:data.revision,ref:shot.ref,provider,prompt,
      seconds:Number(seconds),reference_id:reference||null}),'任务已创建，尚未调用生成。')
  }
  function start(job:VideoTask) {
    const cloud=remote(job.provider)
    if(cloud&&!confirm('确认向 '+providerLabels[job.provider]+' 发送本任务提示词？模型 '+job.model+'，'+job.seconds+' 秒，720p / 16:9。可能产生费用；本软件不估算实时价格或自动重试。'))return
    void perform(()=>videoRequest<VideoTask>(novel,'/'+job.id+'/run',{consent:cloud}),'任务状态已更新')
  }
  function stop(job:VideoTask) {
    if(confirm('停止本地跟踪此任务？不会取消外部平台任务。'))
      void perform(()=>videoRequest<VideoTask>(novel,'/'+job.id+'/abandon',{}),'任务已停止')
  }
  function promptFile(job:VideoTask) {
    downloadBlob(new Blob(['Novel2Film · 手工提示词草稿\n不代表已提交外部任务\n时长：'+job.seconds+' 秒\n原文引用：'+job.ref+'\n\n'+job.prompt],{type:'text/plain;charset=utf-8'}),'video-prompt-'+job.id.slice(0,8)+'.txt')
  }
  return <dialog className="media-dialog video-dialog" aria-label="影视制作" ref={modal} onCancel={e=>{e.preventDefault();e.stopPropagation();if(!busy&&!library)close()}}>
    <header className="media-header"><div><small>分镜与媒体任务 · {novel.title}</small><h2>影视制作</h2></div>
      <div className="media-actions"><button className="secondary" disabled={busy} onClick={()=>setLibrary(true)}>打开素材库</button><button className="secondary" disabled={busy} onClick={close}>关闭影视制作</button></div></header>
    {!ready&&<p className="media-note">FFmpeg 不可用；手工任务仍可创建，素材导入及本地生成需要 FFmpeg。</p>}
    {error&&<p role="alert">{error}</p>}{message&&<p role="status" className="media-note">{message}</p>}
    <div className="media-layout">
      <section className="media-box">
        <h3>新建镜头任务</h3>
        {state.run_id!==data.stages.shots.id||!state.run_id?<p className="media-note">分镜过期或未完成。返回工作台刷新后再创建。</p>:<>
        <label>关联镜头<select aria-label="关联镜头" value={index} disabled={busy} onChange={e=>{let i=Number(e.target.value);setIndex(i);setPrompt(shotPrompt(shots[i]));setSeconds(String(shots[i].seconds))}}>{shots.map((s,i)=><option key={s.ref} value={i}>{String(s.shot)} · {String(s.location).slice(0,30)}</option>)}</select></label>
        <label>制作渠道<select aria-label="制作渠道" value={provider} disabled={busy} onChange={e=>{const v=e.target.value as VideoProvider;setProvider(v);if(remote(v))setReference('')}}>{Object.entries(providerLabels).map(([k,v])=><option value={k} key={k} disabled={remote(k as VideoProvider)&&!providers.find(p=>p.name===k)?.configured}>{v}{remote(k as VideoProvider)?' · '+(providers.find(p=>p.name===k)?.configured?providers.find(p=>p.name===k)?.model:'未配置'):''}</option>)}</select></label>
        <label>目标时长（秒）<input aria-label="目标时长（秒）" type="number" min={selectedProvider?.minimum||1} max={15} value={seconds} disabled={busy} onChange={e=>setSeconds(e.target.value)} /></label>
        <label>参考素材（可选）<select aria-label="参考素材" value={reference} disabled={busy||remote(provider)} onChange={e=>setReference(e.target.value)}><option value="">无</option>{assets.filter(a=>a.mime.startsWith('image/')).map(a=><option key={a.id} value={a.id}>{mediaLabels[a.kind]} · {a.title}</option>)}</select></label>
        <label>画面提示词<textarea aria-label="画面提示词" value={prompt} maxLength={8000} disabled={busy} onChange={e=>setPrompt(e.target.value)} /></label>
        <small>切换镜头将重新填充提示词。Mock 输出为带水印的示意片段；手工渠道不会发起平台调用。云端渠道仅发送提示词，需配置密钥并逐任务确认。</small>
        <button className="primary" disabled={busy||!prompt.trim()||!Number.isInteger(Number(seconds))||Number(seconds)<(selectedProvider?.minimum||1)||Number(seconds)>15} onClick={create}>创建视频任务</button></>}
      </section>
      <section className="media-box">
        <div className="media-header"><h3>视频任务 · {state.jobs.length}</h3><button className="secondary" disabled={busy} onClick={refresh}>刷新任务</button></div>
        <div className="media-list">{state.jobs.map(j=><button className={'media-row '+(j.id===selected?'media-selected':'')} key={j.id} onClick={()=>{pick(j.id);setAttach('')}}>
          <strong>镜头 {j.ordinal} · {providerLabels[j.provider]}</strong><small>{videoLabels[j.status]||j.status}{j.stale?' · 已过期':''}</small></button>)}
          {!state.jobs.length&&!busy&&<p>暂无视频任务</p>}</div>
        {current&&<>
          <h3>镜头 {current.ordinal} · {videoLabels[current.status]}{current.stale?' · 已过期':''}</h3>
          <p>{providerLabels[current.provider]} · {current.seconds} 秒 · {current.model}</p>
          {current.error&&<p role="alert">{current.error}</p>}
          {current.reference_snapshot&&<small>参考：{current.reference_snapshot.title}（仅本地记录）</small>}
          <details><summary>任务提示词与引用</summary><p>{current.prompt}</p><small>{current.ref}</small></details>
          <button className="secondary" onClick={()=>promptFile(current)}>下载任务提示词</button>
          {current.status==='draft'&&<button className="primary" disabled={busy||current.stale||(current.provider==='mock'&&!ready)} onClick={()=>start(current)}>{current.provider==='mock'?'生成 Mock 片段':remote(current.provider)?'确认提交云端生成':'开始手工制作'}</button>}
          {remote(current.provider)&&<>
            <small>平台任务号：{current.remote_id||'尚未取得'}</small>
            {['remote_queued','remote_running','remote_ready','unknown','running'].includes(current.status)&&
              <button className="secondary" disabled={busy} onClick={()=>void perform(()=>videoRequest<VideoTask>(novel,'/'+current.id+'/poll',{}),'平台状态已核对')}>查询平台状态</button>}
            {result?.id===current.id&&current.status==='remote_ready'&&<a className="secondary" href={result.url} target="_blank" rel="noopener noreferrer">打开平台返回的视频链接</a>}
          </>}
          {['awaiting_import','remote_ready'].includes(current.status)&&!current.stale&&<>
            <p>从素材库选择已导入的视频片段；文件由用户手工确认，未自动核验文件是否来自平台。</p>
            <label>关联视频片段<select aria-label="关联视频片段" value={attach} disabled={busy} onChange={e=>setAttach(e.target.value)}><option value="">请选择</option>{assets.filter(a=>a.kind==='clip'&&a.origin==='manual').map(a=><option value={a.id} key={a.id}>{a.title} · {a.seconds?.toFixed(2)} 秒</option>)}</select></label>
            <button className="primary" disabled={busy||!attach} onClick={()=>void perform(()=>videoRequest<VideoTask>(novel,'/'+current.id+'/attach',{asset_id:attach}),'片段已关联')}>确认关联片段</button>
          </>}
          {['draft','awaiting_import','running','unknown','remote_queued','remote_running','remote_ready'].includes(current.status)&&<button className="danger-outline" disabled={busy} onClick={()=>stop(current)}>停止本地跟踪</button>}
          {currentAsset&&<AssetPreview project={novel.project_id} asset={currentAsset}/>}
        </>}
      </section>
    </div>
    <FilmAssembly novel={novel} state={state} assets={assets} revision={data.revision} busy={busy} ready={ready} lock={setBusy} refresh={refresh}/>
    {library&&<MediaLibrary project={novel.project_id} close={()=>{setLibrary(false);void refresh()}}/>}
  </dialog>
}
