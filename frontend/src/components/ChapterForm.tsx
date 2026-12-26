import { useState, type FormEvent } from 'react'
import type { Chapter, OutlineAction } from '../types'

type Props = {
  chapter: Chapter
  next?: Chapter
  action: OutlineAction['action']
  offset: number | null
  size: number
  busy: boolean
  cancel: () => void
  save: (command: OutlineAction) => void
}

const labels = {
  rename: '保存章名', split: '确认拆分', merge: '确认合并', resegment: '应用分段', detect: '确认重新识别',
}

export function ChapterForm({ chapter, next, action, offset, size, busy, cancel, save }: Props) {
  const [title, setTitle] = useState(action === 'rename' ? chapter.title : '')
  const [limit, setLimit] = useState(String(size))
  const needsTitle = action === 'rename' || action === 'split'
  const invalid = (needsTitle && (!title.trim() || Array.from(title.trim()).length > 120))
    || (action === 'split' && offset === null)
    || (action === 'rename' && title.trim() === chapter.title)
    || (action === 'resegment' && Number(limit) === size)

  function submit(e: FormEvent) {
    e.preventDefault()
    if (busy || invalid) return
    const chapter_id = chapter.id
    switch (action) {
      case 'rename': return save({ action, chapter_id, title })
      case 'split': if (offset !== null) save({ action, chapter_id, title, offset }); return
      case 'merge': return save({ action, chapter_id })
      case 'resegment': return save({ action, segment_size: Number(limit) })
      case 'detect': return save({ action })
    }
  }

  return (
    <form className="chapter-form" onSubmit={submit}>
      {needsTitle && <>
        <label htmlFor="chapter-title">{action === 'rename' ? '章节名称' : '新章名称'}</label>
        <input id="chapter-title" value={title} onChange={e => setTitle(e.target.value)}
          autoFocus={action === 'rename'} placeholder="输入章名，最多 120 个字符" disabled={busy} />
        {Array.from(title.trim()).length > 120 && <p role="alert" className="form-error">章名最多 120 个字符。</p>}
        {action === 'split' && <p className="split-position">{offset === null ? '请选择章内的拆分位置' :
          '原文偏移 ' + offset + ' · 前章 ' + (offset - chapter.start) + ' 字符 · 新章 ' + (chapter.end - offset) + ' 字符'}</p>}
      </>}
      {action === 'merge' && <p>将「{next?.title}」并入「{chapter.title}」，保留当前章名。原文保持不变。</p>}
      {action === 'resegment' && <>
        <label htmlFor="segment-size">每段最多字符数</label>
        <input autoFocus type="number" id="segment-size" min={200} max={8000} required step={1}
          value={limit} onChange={e => setLimit(e.target.value)} disabled={busy} />
        <p className="split-position">可设为 200–8,000。对本版本所有章节生效，保留章名和章节边界。</p>
      </>}
      {action === 'detect' && <p>重新识别会替换本版本的手动章名和章节边界，保留原文、每段上限和已有引用。</p>}
      <div className="revision-actions">
        <button className="secondary" type="button" disabled={busy} onClick={cancel}>取消</button>
        <button className="primary" disabled={busy || invalid}>{busy ? '保存中…' : labels[action]}</button>
      </div>
    </form>
  )
}
