export interface Project {
  id: string
  name: string
  description: string | null
  created_at: string
  updated_at: string
}

export interface NewProject {
  name: string
  description: string | null
}

export interface ProjectUpdate {
  name?: string
  description?: string | null
}

export const nameLimit = 100
export const descriptionLimit = 1000

export interface NovelSummary {
  id: string
  project_id: string
  title: string
  source_type: 'paste' | 'txt' | 'docx' | 'pdf'
  version_id: string
  current_version: number
  origin: 'original' | 'user_edit' | 'restore'
  character_count: number
  created_at: string
  updated_at: string
}

export interface NovelDetail extends NovelSummary {
  content: string
  content_hash: string
}

export const novelTitleLimit = 100

export const txtEncodings = {
  'utf-8': 'UTF-8',
  gbk: 'GBK',
  gb18030: 'GB18030',
  'utf-16-le': 'UTF-16 LE',
  'utf-16-be': 'UTF-16 BE',
} as const
export type TxtChoice = 'auto' | keyof typeof txtEncodings

export interface TxtPreview {
  project_id: string
  filename: string
  size_bytes: number
  encoding: keyof typeof txtEncodings
  has_bom: boolean
  character_count: number
  content: string
  preview_token: string
}

export interface VersionSummary {
  novel_id: string
  project_id: string
  version_id: string
  version_number: number
  origin: NovelSummary['origin']
  source_type: NovelSummary['source_type']
  created_at: string
  character_count: number
  content_hash: string
  note: string
  restored_from_number: number | null
  is_current: boolean
}

export interface DiffBlock {
  kind: 'equal' | 'insert' | 'delete' | 'replace'
  before: string
  after: string
}

export interface Comparison {
  project_id: string
  novel_id: string
  from_id: string
  to_id: string
  blocks: DiffBlock[]
  coarse: boolean
}

export interface OutlineVersion {
  version_id: string
  version_number: number
  character_count: number
}

export interface TextSpan {
  id: string
  start: number
  end: number
}

export interface Chapter extends TextSpan {
  title: string
  segments: TextSpan[]
}

export interface Outline extends OutlineVersion {
  project_id: string
  novel_id: string
  is_current: boolean
  revision: number
  segment_size: number
  limited: boolean
  chapters: Chapter[]
}

export type OutlineAction =
  | { action: 'rename', chapter_id: string, title: string }
  | { action: 'split', chapter_id: string, title: string, offset: number }
  | { action: 'merge', chapter_id: string }
  | { action: 'resegment', segment_size: number }
  | { action: 'detect' }

export interface TextReference extends TextSpan {
  project_id: string
  novel_id: string
  version_id: string
  content: string
  kind: 'chapter' | 'segment'
  active: boolean
}
