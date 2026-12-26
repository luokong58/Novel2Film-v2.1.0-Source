import type { NovelDetail, Outline, OutlineAction, OutlineVersion, TextReference, TextSpan } from '../types'
import { request } from './http'

function path(novel: NovelDetail, version: OutlineVersion) {
  return '/api/novel/' + encodeURIComponent(novel.id) + '/versions/' + encodeURIComponent(version.version_id)
}

const invalid = '章节数据与原文不符，请重新加载。'
const integer = Number.isSafeInteger

function check(data: unknown, novel: NovelDetail, version: OutlineVersion): Outline {
  const o = data as Outline | null
  if (!o || o.project_id !== novel.project_id || o.novel_id !== novel.id || o.version_id !== version.version_id
    || o.character_count !== version.character_count || o.version_number !== version.version_number
    || typeof o.is_current !== 'boolean' || typeof o.limited !== 'boolean'
    || !integer(o.segment_size) || o.segment_size < 200 || o.segment_size > 8000
    || !integer(o.revision) || o.revision < 0 || !Array.isArray(o.chapters)) throw new Error(invalid)
  if (!o.revision && !o.chapters.length) return o
  if (!o.revision) throw new Error(invalid)
  // Each interval must touch the next with no gaps or duplicates.
  let cursor = 0
  for (const chapter of o.chapters) {
    if (!chapter || typeof chapter.id !== 'string' || typeof chapter.title !== 'string'
      || chapter.start !== cursor || !Array.isArray(chapter.segments) || !chapter.segments.length) throw new Error(invalid)
    for (const segment of chapter.segments) {
      if (!segment || typeof segment.id !== 'string' || segment.start !== cursor || !integer(segment.end)
        || segment.end <= cursor || segment.end - cursor > o.segment_size) throw new Error(invalid)
      cursor = segment.end
    }
    if (chapter.end !== cursor) throw new Error(invalid)
  }
  if (cursor !== version.character_count) throw new Error(invalid)
  return o
}

export async function getOutline(novel: NovelDetail, version: OutlineVersion, signal: AbortSignal) {
  const data = await request(path(novel, version) + '/chapters', {
    signal, headers: { 'X-Project-ID': novel.project_id },
  })
  return check(data, novel, version)
}

export async function saveOutline(novel: NovelDetail, outline: Outline, action?: OutlineAction) {
  const data = await request(path(novel, outline) + '/chapters', {
    method: action ? 'PATCH' : 'POST',
    headers: { 'X-Project-ID': novel.project_id, 'Content-Type': 'application/json' },
    body: action && JSON.stringify({ expected_revision: outline.revision, ...action }),
  }, '操作超时，请重新加载章节目录后核对。')
  const next = check(data, novel, outline)
  if (!next.revision || (action && next.revision !== outline.revision + 1)) throw new Error(invalid)
  return next
}

export async function readReference(novel: NovelDetail, version: OutlineVersion, span: TextSpan,
                                    kind: TextReference['kind'], signal: AbortSignal): Promise<TextReference> {
  const data = await request(path(novel, version) + '/references/' + encodeURIComponent(span.id), {
    signal, headers: { 'X-Project-ID': novel.project_id },
  }) as TextReference | null
  if (!data || data.project_id !== novel.project_id || data.novel_id !== novel.id || data.version_id !== version.version_id
    || data.id !== span.id || data.kind !== kind || data.start !== span.start || data.end !== span.end
    || typeof data.content !== 'string' || typeof data.active !== 'boolean') throw new Error(invalid)
  if (!data.active) throw new Error('此范围已调整，请重新加载目录。')
  return data
}
