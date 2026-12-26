import { txtEncodings, type NovelDetail, type NovelSummary, type TxtChoice, type TxtPreview } from '../types'
import { request } from './http'

const invalid = '小说数据与当前项目不匹配或格式异常，请刷新后重试。'

function summary(data: unknown, projectId: string): NovelSummary {
  const n = data as Partial<NovelSummary> | null
  if (!n || n.project_id !== projectId || typeof n.id !== 'string' || typeof n.title !== 'string'
    || (n.source_type !== 'paste' && n.source_type !== 'txt' && n.source_type !== 'docx' && n.source_type !== 'pdf') || typeof n.version_id !== 'string'
    || typeof n.current_version !== 'number' || !Number.isInteger(n.current_version) || n.current_version < 1
    || (n.current_version === 1 ? n.origin !== 'original' : n.origin !== 'user_edit' && n.origin !== 'restore')
    || typeof n.character_count !== 'number' || !Number.isInteger(n.character_count) || n.character_count < 1
    || typeof n.created_at !== 'string' || !Number.isFinite(Date.parse(n.created_at))
    || typeof n.updated_at !== 'string' || !Number.isFinite(Date.parse(n.updated_at))) {
    throw new Error(invalid)
  }
  return n as NovelSummary
}

function collection(projectId: string) {
  return '/api/projects/' + encodeURIComponent(projectId) + '/novel'
}

export async function listNovels(projectId: string, signal: AbortSignal): Promise<NovelSummary[]> {
  const rows = await request(collection(projectId), { signal, headers: { 'X-Project-ID': projectId } })
  if (!Array.isArray(rows)) throw new Error(invalid)
  return rows.map(item => summary(item, projectId))
}

export async function createNovel(projectId: string, title: string, content: string) {
  const data = await request(collection(projectId), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Project-ID': projectId },
    body: JSON.stringify({ title, source_type: 'paste', content }),
  })
  return summary(data, projectId)
}

export async function getNovel(projectId: string, novelId: string, signal: AbortSignal): Promise<NovelDetail> {
  const data = await request('/api/novel/' + encodeURIComponent(novelId), {
    signal, headers: { 'X-Project-ID': projectId },
  })
  return novelDetail(data, projectId, novelId)
}

export function novelDetail(data: unknown, projectId: string, novelId: string): NovelDetail {
  const meta = summary(data, projectId)
  const text = data as Partial<NovelDetail>
  if (meta.id !== novelId || typeof text.content !== 'string' || typeof text.content_hash !== 'string') {
    throw new Error(invalid)
  }
  return { ...meta, content: text.content, content_hash: text.content_hash }
}

function txtHeaders(projectId: string, file: File, encoding: TxtChoice) {
  return {
    'Content-Type': 'application/octet-stream',
    'X-Project-ID': projectId,
    'X-File-Name': encodeURIComponent(file.name),
    'X-Text-Encoding': encoding,
  }
}

export async function previewTxt(projectId: string, file: File, choice: TxtChoice, signal: AbortSignal) {
  if (!/\.txt$/i.test(file.name)) throw new Error('只支持 .txt 格式，请重新选择文件。')
  if (!file.size) throw new Error('文件为空，请重新选择。')
  if (file.size > 4 * 1024 * 1024) throw new Error('TXT 文件不能超过 4 MiB。')
  const data = await request(collection(projectId) + '/txt/preview', {
    method: 'POST', body: file, signal, headers: txtHeaders(projectId, file, choice),
  }, '读取超时，请重新预览。尚未保存原文。')
  const p = data as Partial<TxtPreview> | null
  if (!p || p.project_id !== projectId || p.filename !== file.name || p.size_bytes !== file.size
    || typeof p.encoding !== 'string' || !Object.hasOwn(txtEncodings, p.encoding)
    || (choice !== 'auto' && choice !== p.encoding) || typeof p.has_bom !== 'boolean'
    || typeof p.content !== 'string' || !p.content || typeof p.character_count !== 'number'
    || !Number.isInteger(p.character_count) || p.character_count < 1
    || typeof p.preview_token !== 'string' || !/^[0-9a-f]{64}$/.test(p.preview_token)) {
    throw new Error('预览结果与文件不匹配，请重新选择。')
  }
  return p as TxtPreview
}

export async function confirmTxt(projectId: string, file: File, preview: TxtPreview, title: string) {
  const data = await request(collection(projectId) + '/txt/confirm', {
    method: 'POST', body: file, headers: {
      ...txtHeaders(projectId, file, preview.encoding),
      'X-Preview-Token': preview.preview_token,
      'X-Novel-Title': encodeURIComponent(title),
    },
  })
  const novel = summary(data, projectId)
  if (novel.source_type !== 'txt' || novel.character_count !== preview.character_count) throw new Error(invalid)
  return novel
}
