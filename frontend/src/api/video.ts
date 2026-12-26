import type { NovelSummary } from '../types'
import { localRequest } from './media'
export type VideoProvider = 'mock' | 'manual-kling' | 'manual-seedance' | 'kling' | 'seedance'
export type VideoTask = {
  id:string; provider:VideoProvider; model:string; status:string; error:string|null; run_id:number; revision:number
  ref:string; ordinal:number; prompt:string; seconds:number; stale:boolean; reference_id:string|null
  reference_snapshot:{title:string;sha256:string}|null; output_id:string|null; remote_id:string|null
  created_at:string; updated_at:string; result_url?:string|null
}
export const videoLabels:Record<string,string> = {
  draft:'待启动',running:'处理中',awaiting_import:'等待手工导入',succeeded:'已完成',failed:'失败',canceled:'已取消',
  unknown:'提交结果未知',remote_queued:'平台已排队',remote_running:'平台处理中',remote_ready:'平台已生成 · 待导入',abandoned:'停止本地跟踪',
}
export const taskPath=(n:NovelSummary)=>'/api/novel/'+n.id+'/versions/'+n.version_id+'/video-tasks'
export function videoRequest<T>(n:NovelSummary, tail='', data?:unknown) {
  return localRequest<T>(n.project_id,taskPath(n)+tail,data===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
}
export type VideoState = {run_id:number;jobs:VideoTask[]}

export type RemoteVideoProvider = {name:'kling'|'seedance';model:string;configured:boolean;minimum:number;maximum:number}
export function videoProviders(n:NovelSummary) {
  return localRequest<RemoteVideoProvider[]>(n.project_id,'/api/settings/video-providers')
}
