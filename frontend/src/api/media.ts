export type MediaKind = 'character' | 'scene' | 'keyframe' | 'clip' | 'film'
export type MediaAsset = {
  id: string; project_id: string; title: string; kind: MediaKind; mime: string; size: number
  sha256: string; width: number; height: number; seconds: number | null; has_audio: boolean
  origin: string; details: Record<string, unknown>; created_at: string
}
export const mediaLabels: Record<MediaKind, string> = {
  character: '角色参考图', scene: '场景参考图', keyframe: '分镜关键帧', clip: '视频片段', film: '成片',
}
export const mediaPath = (project: string) => '/api/projects/' + encodeURIComponent(project) + '/media'
export async function localRequest<T>(project: string, url: string, options: RequestInit = {}): Promise<T> {
  const r = await fetch(url, { ...options, headers: { 'X-Project-ID': project, ...options.headers }, cache: 'no-store' })
  if (!r.ok) {
    const d = await r.json().catch(() => null)
    throw Error(d?.error?.message || '本机请求失败，请刷新核对状态')
  }
  return (r.status === 204 ? undefined : await r.json()) as T
}
export function listMedia(project: string, signal?: AbortSignal) {
  return localRequest<MediaAsset[]>(project, mediaPath(project), { signal })
}
export function uploadMedia(project: string, kind: MediaKind, title: string, file: File) {
  return localRequest<MediaAsset>(project, mediaPath(project), {
    method: 'POST', headers: { 'X-Media-Title': encodeURIComponent(title), 'X-Media-Kind': kind,
      'Content-Type': 'application/octet-stream' }, body: file,
  })
}
export function removeMedia(project: string, id: string) {
  return localRequest<void>(project, mediaPath(project) + '/' + id, { method: 'DELETE' })
}
export async function mediaBlob(project: string, id: string, signal?: AbortSignal) {
  const r = await fetch(mediaPath(project) + '/' + id + '/content', { headers: { 'X-Project-ID': project }, signal, cache: 'no-store' })
  if (!r.ok) throw Error('素材无法读取，请刷新后重试')
  return r.blob()
}
export function capabilities(project: string) {
  return localRequest<{ffmpeg: boolean}>(project, '/api/media/capabilities')
}
export const mediaFilename = (asset: MediaAsset) => 'Novel2Film-' + asset.origin + '-' + asset.id.slice(0, 8) +
  ({'image/png':'.png','image/jpeg':'.jpg','image/webp':'.webp','video/mp4':'.mp4','video/webm':'.webm'} as Record<string,string>)[asset.mime]
