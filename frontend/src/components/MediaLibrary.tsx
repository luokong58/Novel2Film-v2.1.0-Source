import { useEffect, useRef, useState } from 'react'
import { capabilities, listMedia, mediaBlob, mediaFilename, mediaLabels, removeMedia, uploadMedia, type MediaAsset, type MediaKind } from '../api/media'
import { downloadBlob } from '../api/studio'
import './media.css'
import { ProjectVideoTasks } from './ProjectVideoTasks'

export function AssetPreview({ project, asset }: { project: string; asset: MediaAsset }) {
  const [url, setUrl] = useState('')
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    let blobUrl = ''
    setUrl(''); setError('')
    mediaBlob(project, asset.id, controller.signal).then(blob => {
      if (controller.signal.aborted) return
      blobUrl = URL.createObjectURL(blob)
      setUrl(blobUrl)
    }).catch(e => { if (!controller.signal.aborted) setError(String(e)) })
    return () => { controller.abort(); if (blobUrl) URL.revokeObjectURL(blobUrl) }
  }, [project, asset.id])
  return error ? <p role="alert">{error}</p> : !url ? <p role="status">正在读取素材…</p>
    : <>{asset.mime.startsWith('image/') ? <img src={url} alt={asset.title} className="media-preview" />
      : <video src={url} controls preload="metadata" className="media-preview" />}
      <button type="button" className="secondary" onClick={async () => downloadBlob(await (await fetch(url)).blob(), mediaFilename(asset))}>下载素材</button>
    </>
}

export function MediaLibrary({ project, close }: { project: string; close: () => void }) {
  const modal = useRef<HTMLDialogElement>(null)
  const [assets, setAssets] = useState<MediaAsset[]>([])
  const [selected, pick] = useState<string>()
  const [kind, setKind] = useState<MediaKind>('character')
  const [filter, setFilter] = useState<MediaKind | 'all'>('all')
  const [file, setFile] = useState<File>()
  const [title, setTitle] = useState('')
  const [ready, setReady] = useState<boolean>()
  const [busy, setBusy] = useState(true)
  const [error, setError] = useState('')
  const input = useRef<HTMLInputElement>(null)
  async function refresh() {
    setBusy(true); setError('')
    try { const [items, tools] = await Promise.all([listMedia(project), capabilities(project)])
      setAssets(items); setReady(tools.ffmpeg); pick(old => items.some(a => a.id === old) ? old : undefined)
    } catch(e) { setError(String(e)) }
    finally { setBusy(false) }
  }
  useEffect(() => { modal.current?.showModal(); void refresh() }, [])
  async function save() {
    if (!file || busy) return
    setBusy(true); setError('')
    try {
      const asset = await uploadMedia(project, kind, title, file)
      await refresh(); pick(asset.id); setFile(undefined); setTitle(''); if(input.current) input.current.value = ''
    } catch(e) { setError(String(e)) } finally { setBusy(false) }
  }
  async function del(asset: MediaAsset) {
    if (!confirm('永久删除素材「' + asset.title + '」？')) return
    setBusy(true); setError('')
    try { await removeMedia(project, asset.id); pick(undefined); await refresh() }
    catch(e) { setError(String(e)) } finally { setBusy(false) }
  }
  const current = assets.find(x => x.id === selected)
  return <dialog ref={modal} className="media-dialog" aria-label="媒体素材库" onCancel={e => {e.preventDefault(); e.stopPropagation(); if (!busy) close()}}>
    <header className="media-header"><div><small>项目素材 · 本机 SQLite</small><h2>媒体素材库</h2></div><button className="secondary" disabled={busy} onClick={close}>关闭素材库</button></header>
    {ready === false && <p role="status" className="media-note">未检测到 FFmpeg / ffprobe。可以读取已有素材；桌面版请重新解压完整安装包，源码版请检查媒体工具路径。</p>}
    {error && <p role="alert" className="form-error">{error}</p>}
    <div className="media-layout">
      <section className="media-box">
        <h3>导入素材</h3>
        <label>素材类别<select aria-label="素材类别" value={kind} disabled={busy} onChange={e => {setKind(e.target.value as MediaKind);setFile(undefined);if(input.current) input.current.value=''}}>{Object.entries(mediaLabels).filter(([k])=>k!=='film').map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
        <label>素材名称<input aria-label="素材名称" value={title} maxLength={100} disabled={busy} onChange={e=>setTitle(e.target.value)} /></label>
        <label>选择媒体文件<input aria-label="选择媒体文件" type="file" ref={input} accept={kind==='clip'?'.mp4,.webm':'.png,.jpg,.jpeg,.webp'} disabled={busy} onChange={e=>{const f=e.target.files?.[0];setFile(f);if(f)setTitle(f.name.replace(/\.[^.]+$/, '').slice(0,100))}} /></label>
        {file && <small>{file.name} · {(file.size/1048576).toFixed(2)} MiB</small>}
        <button className="primary" disabled={busy || !file || !title.trim() || !ready} onClick={save}>{busy?'处理中…':'保存素材'}</button>
        <small>图片 8 MiB、视频 64 MiB；原始字节与元数据一起存储，不会上传到外部。</small>
        <hr/>
        <div className="media-header"><h3>素材列表 · {assets.length}</h3><button className="secondary" disabled={busy} onClick={refresh}>刷新素材</button></div>
        <label>筛选<select aria-label="筛选素材" value={filter} onChange={e=>setFilter(e.target.value as MediaKind|'all')}><option value="all">全部</option>{Object.entries(mediaLabels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
        <div className="media-list">{assets.filter(x=>filter==='all'||x.kind===filter).map(a=><button className={'media-row '+(selected===a.id?'media-selected':'')} key={a.id} onClick={()=>pick(a.id)}><strong>{a.title}</strong><small>{mediaLabels[a.kind]} · {a.origin} · {(a.size/1048576).toFixed(2)} MiB</small></button>)}
          {!assets.filter(x=>filter==='all'||x.kind===filter).length&&!busy&&<p>没有匹配素材</p>}
        </div>
      </section>
      <section className="media-box">
        {current ? <><h3>{current.title}</h3><p>{mediaLabels[current.kind]} · {current.width} × {current.height}{current.seconds!==null?' · '+current.seconds.toFixed(2)+' 秒':''}</p>
          <AssetPreview project={project} asset={current} /><details><summary>素材标识与来源</summary><p>SHA-256：{current.sha256}</p><p>来源：{current.origin}</p>{current.kind==='film'&&<><p>{current.details.contains_mock?'包含 Mock 示意片段':'不含 Mock 标记的任务片段（手工来源未经核验）'}</p><pre className="film-manifest">{JSON.stringify(current.details,null,2)}</pre></>}</details>
          <button className="danger-outline" disabled={busy} onClick={()=>del(current)}>删除素材</button></> : <p>选择素材查看与下载。</p>}
      </section>
    </div>
    <ProjectVideoTasks project={project}/>
  </dialog>
}
