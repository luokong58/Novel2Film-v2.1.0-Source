import { useState } from 'react'
import type { NovelSummary } from '../types'
import { videoRequest, type VideoState } from '../api/video'
import type { MediaAsset } from '../api/media'
import { AssetPreview } from './MediaLibrary'
export function FilmAssembly({novel,state,assets,revision,busy,ready,lock,refresh}:{novel:NovelSummary;state:VideoState;assets:MediaAsset[];revision:number;busy:boolean;ready:boolean;lock:(v:boolean)=>void;refresh:()=>Promise<void>}) {
  const [ids,setIds]=useState<string[]>([])
  const [choice,setChoice]=useState('')
  const [title,setTitle]=useState(novel.title+' · 成片')
  const [film,setFilm]=useState<MediaAsset>()
  const [error,setError]=useState('')
  const [rendering,setRendering]=useState(false)
  const candidates=state.jobs.filter(j=>!j.stale&&j.status==='succeeded'&&assets.some(a=>a.id===j.output_id))
  const clip=(id:string)=>assets.find(a=>a.id===candidates.find(j=>j.id===id)?.output_id)
  const duration=ids.reduce((sum,id)=>sum+(clip(id)?.seconds||0),0)
  const valid=ids.every(id=>!!clip(id))
  function move(i:number,delta:number) {
    const next=[...ids]; [next[i],next[i+delta]]=[next[i+delta],next[i]];setIds(next)
  }
  async function assemble() {
    setRendering(true);lock(true);setError('')
    try {
      const a=await videoRequest<MediaAsset>(novel,'/assemble',{title,task_ids:ids,run_id:state.run_id,revision})
      setFilm(a); await refresh()
    } catch(e) {setError(String(e))}
    finally {setRendering(false);lock(false)}
  }
  return <section className="media-box film-assembly" aria-label="成片合成">
    <h3>成片合成</h3><p className="media-note">按所选顺序拼接当前分镜的完成片段；保留已有声音，无声片段补静音。输出 MP4，最多 20 段、180 秒。</p>
    <label>选择完成片段<select aria-label="选择完成片段" disabled={busy} value={choice} onChange={e=>setChoice(e.target.value)}>
      <option value="">请选择</option>{candidates.filter(j=>!ids.includes(j.id)).map(j=><option key={j.id} value={j.id}>镜头 {j.ordinal} · {clip(j.id)?.title} · {clip(j.id)?.seconds?.toFixed(2)} 秒</option>)}
    </select></label>
    <button className="secondary" disabled={busy||!choice||ids.length>=20||!candidates.some(j=>j.id===choice)||ids.includes(choice)} onClick={()=>{setIds([...ids,choice]);setChoice('')}}>加入成片</button>
    <ol>{ids.map((id,i)=><li key={id}><span>{clip(id)?.title||'片段已过期'}{clip(id)?.origin==='mock'?' · Mock':''}</span><div className="media-actions"><button disabled={busy||i===0} aria-label={'上移片段 '+(i+1)} onClick={()=>move(i,-1)}>↑</button><button disabled={busy||i===ids.length-1} aria-label={'下移片段 '+(i+1)} onClick={()=>move(i,1)}>↓</button><button disabled={busy} onClick={()=>setIds(ids.filter(x=>x!==id))}>移除</button></div></li>)}</ol>
    <p>实际时长约 {duration.toFixed(2)} 秒{ids.some(id=>clip(id)?.origin==='mock')?' · 包含 Mock 示意画面':''}</p>
    <label>成片名称<input aria-label="成片名称" value={title} maxLength={100} disabled={busy} onChange={e=>setTitle(e.target.value)} /></label>
    <button className="primary" disabled={busy||!ready||!ids.length||!valid||duration>180||!title.trim()||!state.run_id} onClick={()=>void assemble()}>{rendering?'正在本地合成…':'合成 MP4'}</button>
    {error&&<p role="alert">{error}</p>}
    {film&&<><p role="status">已保存成片：{film.title}{film.details.contains_mock?'（包含 Mock）':''}。素材库中可再次下载。</p><AssetPreview project={novel.project_id} asset={film}/></>}
  </section>
}
