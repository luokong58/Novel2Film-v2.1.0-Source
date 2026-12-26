import { request } from './http'
import type { NewProject, Project, ProjectUpdate } from '../types'

const base = '/api/projects'
const invalidResponse = '项目接口返回的数据异常，请确认后端版本。'

function isProject(item: unknown): item is Project {
  if (!item || typeof item !== 'object') return false
  const p = item as Partial<Project>
  return typeof p.id === 'string' && typeof p.name === 'string'
    && (p.description === null || typeof p.description === 'string')
    && typeof p.created_at === 'string' && Number.isFinite(Date.parse(p.created_at))
    && typeof p.updated_at === 'string' && Number.isFinite(Date.parse(p.updated_at))
}

export async function listProjects(signal: AbortSignal): Promise<Project[]> {
  const data = await request(base, { signal })
  if (!Array.isArray(data) || !data.every(isProject)) throw new Error(invalidResponse)
  return data
}

export async function getProject(id: string, signal: AbortSignal): Promise<Project> {
  const data = await request(base + '/' + encodeURIComponent(id), { signal })
  if (!isProject(data)) throw new Error(invalidResponse)
  return data
}

export async function createProject(input: NewProject): Promise<Project> {
  const data = await request(base, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
  if (!isProject(data)) throw new Error(invalidResponse)
  return data
}

export async function updateProject(id: string, input: ProjectUpdate): Promise<Project> {
  const data = await request(base + '/' + encodeURIComponent(id), {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
  if (!isProject(data)) throw new Error(invalidResponse)
  return data
}

export async function deleteProject(id: string, novelCount: number, mediaCount = 0): Promise<void> {
  await request(base + '/' + encodeURIComponent(id), {
    method: 'DELETE',
    headers: { 'X-Project-ID': id, 'X-Confirm-Novel-Count': String(novelCount), 'X-Confirm-Media-Count': String(mediaCount) },
  })
}
