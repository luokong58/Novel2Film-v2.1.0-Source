import type { Comparison, NovelDetail, VersionSummary } from '../types'
import { request } from './http'
import { novelDetail } from './novels'

function root(novel: NovelDetail) {
  return '/api/novel/' + encodeURIComponent(novel.id) + '/versions'
}

async function save(novel: NovelDetail, suffix: string, fields: Record<string, string>) {
  const data = await request(root(novel) + suffix, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Project-ID': novel.project_id },
    body: JSON.stringify({ expected_version_id: novel.version_id, ...fields }),
  }, '保存超时，请先核对历史版本。')
  const result = novelDetail(data, novel.project_id, novel.id)
  if (result.current_version !== novel.current_version + 1 || result.version_id === novel.version_id) {
    throw new Error('返回的版本不符，请核对历史版本。')
  }
  return result
}

export function saveRevision(novel: NovelDetail, content: string, note: string) {
  return save(novel, '', note.trim() ? { content, note: note.trim() } : { content })
}

const invalid = '版本数据与当前小说不匹配，请重新打开小说。'

function versionSummary(value: unknown, novel: NovelDetail): VersionSummary {
  const v = value as Partial<VersionSummary> | null
  if (!v || v.project_id !== novel.project_id || v.novel_id !== novel.id || v.source_type !== novel.source_type
    || typeof v.version_id !== 'string' || typeof v.is_current !== 'boolean'
    || typeof v.version_number !== 'number' || !Number.isInteger(v.version_number) || v.version_number < 1
    || typeof v.note !== 'string' || typeof v.content_hash !== 'string' || !/^[0-9a-f]{64}$/.test(v.content_hash)
    || typeof v.character_count !== 'number' || v.character_count < 1 || !Number.isInteger(v.character_count)
    || typeof v.created_at !== 'string' || !Number.isFinite(Date.parse(v.created_at))
    || (v.restored_from_number !== null && (typeof v.restored_from_number !== 'number'
      || !Number.isInteger(v.restored_from_number) || v.restored_from_number < 1
      || v.restored_from_number >= v.version_number))
    || v.origin !== (v.version_number === 1 ? 'original' : v.restored_from_number ? 'restore' : 'user_edit')) {
    throw new Error(invalid)
  }
  return v as VersionSummary
}

function read(novel: NovelDetail, path: string, signal: AbortSignal) {
  return request(root(novel) + path, { signal, headers: { 'X-Project-ID': novel.project_id } })
}

export async function listVersions(novel: NovelDetail, signal: AbortSignal) {
  const data = await read(novel, '', signal)
  if (!Array.isArray(data) || !data.length) throw new Error(invalid)
  const rows = data.map(row => versionSummary(row, novel))
  if (rows.some((row, i) => row.is_current !== (i === 0) || row.version_number !== rows.length - i)) {
    throw new Error(invalid)
  }
  return rows
}

export async function getVersion(novel: NovelDetail, version: VersionSummary, signal: AbortSignal) {
  const data = await read(novel, '/' + encodeURIComponent(version.version_id), signal)
  const info = versionSummary(data, novel)
  const content = (data as { content?: unknown }).content
  if (info.version_id !== version.version_id || info.content_hash !== version.content_hash
    || typeof content !== 'string') throw new Error(invalid)
  return content
}

export async function compareVersions(novel: NovelDetail, from: string, to: string, signal: AbortSignal) {
  const params = new URLSearchParams({ from_id: from, to_id: to })
  const data = await read(novel, '/compare?' + params, signal) as Partial<Comparison> | null
  if (!data || data.project_id !== novel.project_id || data.novel_id !== novel.id
    || data.from_id !== from || data.to_id !== to || typeof data.coarse !== 'boolean'
    || !Array.isArray(data.blocks) || !data.blocks.length
    || data.blocks.some(b => !b || !['equal', 'insert', 'delete', 'replace'].includes(b.kind)
      || typeof b.before !== 'string' || typeof b.after !== 'string')) throw new Error(invalid)
  return data as Comparison
}

export function restoreVersion(novel: NovelDetail, version: VersionSummary) {
  return save(novel, '/' + encodeURIComponent(version.version_id) + '/restore', {})
}
