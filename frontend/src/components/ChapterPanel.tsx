import { useCallback, useEffect, useRef, useState } from 'react'
import { getOutline, readReference, saveOutline } from '../api/chapters'
import type { Chapter, NovelDetail, Outline, OutlineAction, OutlineVersion } from '../types'
import { useResource } from '../useResource'
import { ChapterForm } from './ChapterForm'
import { Icon } from './Icon'
import { RequestState } from './ProjectInfo'
import './chapters.css'

type Props = {
  novel: NovelDetail
  version: OutlineVersion
  fromHistory: boolean
  busy: boolean
  setBusy: (value: boolean) => void
  onBack: () => void
}

type Operation = OutlineAction['action']
const messages: Record<Operation, string> = {
  rename: '章名已更新', split: '已拆分为两章', merge: '已合并相邻章节',
  resegment: '已按新上限分段', detect: '已重新识别章节',
}

function ChapterText({ novel, outline, chapter, splitting, onPosition, refresh }: {
  novel: NovelDetail, outline: Outline, chapter: Chapter, splitting: boolean
  onPosition: (offset: number | null) => void, refresh: () => void
}) {
  const [segment, setSegment] = useState(-1)
  const [copy, setCopy] = useState('')
  const whole = segment < 0 || splitting
  const ref = whole ? chapter : chapter.segments[segment]
  const load = useCallback((signal: AbortSignal) =>
    readReference(novel, outline, ref, whole ? 'chapter' : 'segment', signal), [novel, outline, ref, whole])
  const { resource } = useResource(load)

  function show(index: number) {
    setSegment(index)
    setCopy('')
  }

  async function copyId() {
    try {
      await navigator.clipboard.writeText(ref.id)
      setCopy('已复制')
    } catch {
      setCopy('请选中下方 ID 复制')
    }
  }

  return (
    <>
      {!splitting && (
        <div className="chapter-controls">
          <select aria-label="阅读范围" value={segment} onChange={e => show(Number(e.target.value))}>
            <option value={-1}>整章阅读</option>
            {chapter.segments.map((s, i) =>
              <option value={i} key={s.id}>第 {i + 1} 段 · {(s.end - s.start).toLocaleString()} 字符</option>)}
          </select>
          {!whole && <>
            <button aria-label="上一段" className="icon-button" disabled={segment === 0}
              onClick={() => show(segment - 1)}><Icon name="back" size={16} /></button>
            <button aria-label="下一段" className="icon-button" disabled={segment + 1 === chapter.segments.length}
              onClick={() => show(segment + 1)}><Icon name="arrow" size={16} /></button>
          </>}
          <span>{(ref.end - ref.start).toLocaleString()} 字符</span>
        </div>
      )}
      {resource.status === 'loading' && <p role="status">正在读取原文…</p>}
      {resource.status === 'error' && <RequestState message={resource.message} retry={refresh} />}
      {resource.status === 'ready' && resource.data.id === ref.id && (splitting ?
        <SplitText content={resource.data.content} start={ref.start} onPosition={onPosition} /> :
        <article key={ref.id} tabIndex={0} className="reading-text" aria-label={whole ? '章节正文' : '分段正文'}>
          {resource.data.content}
        </article>
      )}
      {!splitting && (
        <details className="chapter-ref">
          <summary>原文引用 · 偏移 [{ref.start}, {ref.end})</summary>
          <div>
            <code>{ref.id}</code>
            <button className="revision-link" onClick={copyId}>{copy || '复制引用 ID'}</button>
          </div>
        </details>
      )}
    </>
  )
}

// A textarea counts UTF-16 units and turns each CRLF into one LF. The API uses
// absolute code-point offsets in the untouched text, including both CR and LF.
function SplitText({ content, start, onPosition }: {
  content: string, start: number, onPosition: (offset: number | null) => void
}) {
  const [position, setPosition] = useState('')
  const [preview, setPreview] = useState('')

  // The numeric field is also usable on platforms where a read-only textarea
  // scrolls instead of moving the caret with arrow keys.
  function locate(value: string, fromCaret: boolean) {
    const target = Number(value)
    let raw = 0, points = 0, visible = 0
    while ((fromCaret ? visible : points) < target && raw < content.length) {
      if (content.startsWith('\r\n', raw)) {
        raw += 2
        points += 2
        visible++
      } else {
        const width = content.codePointAt(raw)! > 0xffff ? 2 : 1
        raw += width
        visible += width
        points++
      }
    }
    setPosition(fromCaret ? (points ? String(points) : '') : value)
    if (!points || raw === content.length || (fromCaret ? visible : points) !== target) {
      onPosition(null)
      setPreview('')
      return
    }
    const first = Array.from(content.slice(raw, raw + 60)).slice(0, 26).join('')
    setPreview(first.replace(/\r\n?|\n/g, '↵'))
    onPosition(start + points)
  }
  function caret(element: HTMLTextAreaElement) {
    locate(element.selectionStart === element.selectionEnd ? String(element.selectionStart) : '', true)
  }
  return (
    <>
      <p className="split-guide">点击下方正文选择新章起点，或输入前章保留的字符数。</p>
      <textarea autoFocus className="split-text" aria-label="选择拆分位置" rows={6}
        readOnly value={content.replace(/\r\n?/g, '\n')} onSelect={e => caret(e.currentTarget)}
        onClick={e => caret(e.currentTarget)} onKeyUp={e => caret(e.currentTarget)} />
      <div className="split-preview">
        <label>前章字符数<input type="number" min="1" step="1" value={position}
          onChange={e => locate(e.target.value, false)} /></label>
        {preview && <span>新章开头　{preview}</span>}
      </div>
    </>
  )
}

function Workspace({ novel, busy, setBusy, initial, refresh }: Props & { initial: Outline, refresh: () => void }) {
  const [outline, setOutline] = useState(initial)
  const [index, setIndex] = useState(0)
  const [operation, setOperation] = useState<Operation | null>(null)
  const [offset, setOffset] = useState<number | null>(null)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const { chapters } = outline
  const activeRow = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    activeRow.current?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
  }, [index, outline.revision])
  const chapter = chapters[index]
  const next = chapters[index + 1]
  const editable = outline.is_current && novel.version_id === outline.version_id

  function begin(action: Operation | null) {
    setNotice('')
    setError('')
    setOffset(null)
    setOperation(action)
  }

  async function save(command?: OutlineAction) {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const result = await saveOutline(novel, outline, command)
      setOutline(result)
      setIndex(command?.action === 'split' ? index + 1 : command?.action === 'detect' ? 0 : index)
      begin(null)
      setNotice(command ? messages[command.action] : '已生成章节目录')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '保存失败，请重试。')
    } finally {
      setBusy(false)
    }
  }

  const feedback = error ? (
    <div role="alert" className="form-error">{error} <button className="revision-link" onClick={refresh}>
      重新加载目录
    </button></div>
  ) : notice && <p role="status" className="chapter-success">{notice}</p>

  if (!outline.revision) {
    return (
      <div className="chapter-legacy">
        <p>这个版本还没有章节目录。生成目录会保留原文和版本号。</p>
        <button disabled={busy} className="primary" onClick={() => save()}>{busy ? '识别中…' : '识别章节'}</button>
        {feedback}
      </div>
    )
  }
  return (
    <>
      {outline.limited && <p className="form-error">疑似标题超过 5,000 条，已按全文分段。</p>}
      <div className="chapter-layout">
        <aside aria-label="章节目录">
          <div className="chapter-count">
            <h3>章节目录</h3>
            <span>{chapters.length} 章 · {chapters.reduce((sum, c) => sum + c.segments.length, 0)} 段</span>
          </div>
          <div className="chapter-list">
            {chapters.map((item, i) => (
              <button disabled={busy || !!operation} aria-pressed={index === i} key={item.id}
                ref={index === i ? activeRow : null}
                onClick={() => { setIndex(i); setNotice('') }}>
                <span>{String(i + 1).padStart(2, '0')}</span>
                <div><strong>{item.title}</strong>
                  <small>{(item.end - item.start).toLocaleString()} 字符 · {item.segments.length} 段</small>
                </div>
              </button>
            ))}
          </div>
          {editable && <div className="chapter-settings">
            <button className="revision-link" disabled={!!operation} onClick={() => begin('resegment')}>分段设置</button>
            <button className="revision-link" disabled={!!operation} onClick={() => begin('detect')}>重新识别</button>
          </div>}
        </aside>
        <section className="chapter-page">
          <div className="chapter-heading">
            <h3>{chapter.title}</h3>
            {editable && !operation && <div className="chapter-tools">
              <button onClick={() => begin('rename')}>改章名</button>
              <button onClick={() => begin('split')}>拆分章节</button>
              <button disabled={!next} onClick={() => begin('merge')}>合并下一章</button>
            </div>}
          </div>
          {(!operation || operation === 'split') &&
            <ChapterText key={chapter.id + ':' + outline.revision} novel={novel} outline={outline} chapter={chapter}
              splitting={operation === 'split'} onPosition={setOffset} refresh={refresh} />}
          {operation && <ChapterForm action={operation} busy={busy} chapter={chapter} next={next}
            size={outline.segment_size} offset={offset} cancel={() => begin(null)} save={save} />}
          {feedback}
        </section>
      </div>
    </>
  )
}

export function ChapterPanel(props: Props) {
  const { novel, version, busy, fromHistory, onBack } = props
  const load = useCallback((signal: AbortSignal) => getOutline(novel, version, signal), [novel, version])
  const { resource, reload } = useResource(load)
  return (
    <div className="chapter-panel">
      <div className="chapter-top">
        <button className="revision-link" disabled={busy} onClick={onBack}>
          <Icon name="back" size={16} />{fromHistory ? '返回历史版本' : '返回正文'}
        </button>
        <span>原文 V{version.version_number}{resource.status === 'ready' && !resource.data.is_current && ' · 历史只读'}</span>
      </div>
      {resource.status === 'loading' && <p role="status">正在读取章节…</p>}
      {resource.status === 'error' && <RequestState message={resource.message} retry={reload} />}
      {resource.status === 'ready' && <Workspace {...props} initial={resource.data} refresh={reload} />}
    </div>
  )
}
