import type { NovelSummary } from '../types'

export const names = { analysis: '小说理解', script: '分场剧本', shots: '影视分镜' }
export type Stage = keyof typeof names
export const stages = Object.keys(names) as Stage[]
export type Item = { ref: string; [key: string]: string | number | string[] }
export type Provider = {
  name: string
  model: string
  configured: boolean
  reason?: string
  failure?: string
  edited?: boolean
}
export type Result = { status: string; channel: Provider; output: Item[]; id: number }
export type StudioData = {
  revision: number
  current: boolean
  expected: number
  stages: Record<Stage, Result>
  sources: Record<string, string>
  history: {
    id: number
    stage: Stage
    status: string
    started: string
    channel: Provider
  }[]
}
export const labels: Record<string, string> = {
  characters: '人物', location: '场景', world: '世界观', relations: '关系',
  summary: '摘要', event: '事件', timeline: '时间线', uncertainty: '存疑',
  scene: '场次', action: '动作', dialogue: '对白', adaptation: '改编',
  shot: '镜号', framing: '景别', angle: '角度', movement: '运镜',
  visual: '画面', sound: '声音', seconds: '时长（秒）',
  success: '完成', pending: '待运行', failed: '失败', stale: '需重跑', running: '运行中',
}

export const fields: Record<Stage, string[]> = {
  analysis: ['summary', 'characters', 'location', 'world', 'relations', 'event', 'timeline', 'uncertainty'],
  script: ['scene', 'location', 'characters', 'action', 'dialogue', 'adaptation'],
  shots: ['shot', 'location', 'characters', 'framing', 'angle', 'movement', 'visual', 'sound', 'seconds'],
}

export const studioPath = (novel: NovelSummary) =>
  '/api/novel/' + novel.id + '/versions/' + novel.version_id + '/studio'

export async function studioRequest<T>(novel: NovelSummary, path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, {
    headers: { 'X-Project-ID': novel.project_id, 'Content-Type': 'application/json' },
    method: body === undefined ? 'GET' : 'POST',
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: 'no-store',
  })
  const d = await r.json()
  if (!r.ok) throw Error(d.error?.message || '请求失败')
  return d
}

export const exportFormats = {
  'analysis-md': { stage: 'analysis', filename: 'analysis.md', label: '小说理解 Markdown' },
  'script-md': { stage: 'script', filename: 'screenplay.md', label: '分场剧本 Markdown' },
  'storyboard-csv': { stage: 'shots', filename: 'storyboard.csv', label: '分镜表 CSV' },
  'video-prompts': { stage: 'shots', filename: 'video-prompts.txt', label: '视频提示词 TXT' },
} as const
export type ExportKind = keyof typeof exportFormats

export async function fetchExport(novel: NovelSummary, data: StudioData, kind: ExportKind, includeSource: boolean) {
  const query = new URLSearchParams({
    expected: String(data.expected), revision: String(data.revision),
    include_source: String(includeSource && kind !== 'video-prompts'),
  })
  const response = await fetch(studioPath(novel) + '/export/' + kind + '?' + query, {
    headers: { 'X-Project-ID': novel.project_id }, cache: 'no-store',
  })
  if (!response.ok) {
    const d = await response.json()
    throw Error(d.error?.message || '导出失败')
  }
  return response.blob()
}
export function downloadBlob(blob: Blob, name: string) {
  const link = document.createElement('a')
  const url = URL.createObjectURL(blob)
  link.href = url
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 3000)
}
