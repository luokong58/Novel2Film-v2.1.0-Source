import { useCallback, useEffect, useState } from 'react'
import { getNovel } from '../api/novels'
import { restoreVersion, saveRevision } from '../api/versions'
import type { NovelDetail, OutlineVersion, VersionSummary } from '../types'
import { useResource } from '../useResource'
import { Icon } from './Icon'
import { NovelDialog } from './NovelDialogs'
import { dateFormat, RequestState } from './ProjectInfo'
import { ChapterPanel } from './ChapterPanel'
import { VersionHistory } from './VersionHistory'
import './versions.css'

type Props = { projectId: string, novelId: string, onClose: (changed: boolean) => void }
type Mode = 'read' | 'edit' | 'history'

// Textareas normalize line endings. Map unchanged edges back to raw input
// so editing a word doesn't rewrite CRLF or CR throughout a manuscript.
function mergeInput(raw: string, next: string): string {
  if (!raw.includes('\r')) return next
  const old = raw.replace(/\r\n?/g, '\n')
  if (old === next) return raw
  let start = 0, end = 0
  const shared = Math.min(old.length, next.length)
  while (start < shared && old[start] === next[start]) start++
  while (end < shared - start && old[old.length - end - 1] === next[next.length - end - 1]) end++
  let left = 0, right = raw.length
  for (let i = 0; i < start; i++) left += raw.startsWith('\r\n', left) ? 2 : 1
  for (let i = 0; i < end; i++) right -= raw.endsWith('\r\n', right) ? 2 : 1
  const rest = next.slice(start, next.length - end) + raw.slice(right)
  // Deleting text between a lone CR and an LF must still leave two line breaks.
  const separator = raw[left - 1] === '\r' && rest.startsWith('\n') ? '\n' : ''
  return raw.slice(0, left) + separator + rest
}

function characterCount(text: string) {
  let count = 0
  for (let i = 0; i < text.length; count++) i += text.codePointAt(i)! > 0xffff ? 2 : 1
  return count.toLocaleString('zh-CN')
}

export function ReadNovelDialog({ projectId, novelId, onClose }: Props) {
  const load = useCallback((signal: AbortSignal) => getNovel(projectId, novelId, signal), [projectId, novelId])
  const { resource, reload } = useResource(load)
  const [saved, setSaved] = useState<NovelDetail | null>(null)
  const novel = saved ?? (resource.status === 'ready' ? resource.data : null)
  const [mode, setMode] = useState<Mode>('read')
  const [draft, setDraft] = useState('')
  const [note, setNote] = useState('')
  const [outline, setOutline] = useState<OutlineVersion | null>(null)
  const [restoreTarget, setRestoreTarget] = useState<VersionSummary | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const dirty = mode === 'edit' && (draft !== novel?.content || note !== '')

  useEffect(() => {
    if (!dirty) return
    const guard = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = true }
    window.addEventListener('beforeunload', guard)
    return () => window.removeEventListener('beforeunload', guard)
  }, [dirty])

  function cancelRestore() {
    setError('')
    setRestoreTarget(null)
  }

  function close() {
    if (busy) return
    if (restoreTarget) return cancelRestore()
    if (!dirty || window.confirm('有尚未保存的修改，确认放弃并关闭？')) onClose(!!saved)
  }

  function read() {
    setError('')
    setRestoreTarget(null)
    setDraft('')
    setNote('')
    setMode('read')
  }

  async function submit() {
    if (!novel || busy) return
    if (!restoreTarget && (!draft.replace(/[\u200b\ufeff]/gu, '').trim() || draft.includes('\0'))) {
      return setError('正文不能全为空白或含有空字符。')
    }
    if ([...note.trim()].length > 200) return setError('版本说明最多 200 个字符。')
    setError('')
    setBusy(true)
    try {
      const result = restoreTarget
        ? await restoreVersion(novel, restoreTarget)
        : await saveRevision(novel, draft, note)
      setSaved(result)
      setNotice(restoreTarget
        ? '已将 V' + restoreTarget.version_number + ' 恢复为 V' + result.current_version + '，历史版本已保留。'
        : '已保存为 V' + result.current_version + '，历史版本已保留。')
      read()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '保存失败，请重试。')
    } finally {
      setBusy(false)
    }
  }

  return (
    <NovelDialog title={novel?.title ?? '查看小说'} busy={busy} onClose={close}>
      {resource.status === 'loading' && <RequestState />}
      {resource.status === 'error' && <RequestState message={resource.message} retry={reload} />}
      {novel && (
        <>
          {outline && outline.version_id !== novel.version_id ? (
            <div className="reading-meta">
              <span className="version-tag">历史版本 · V{outline.version_number}</span>
              <span>{outline.character_count.toLocaleString('zh-CN')} 字符</span>
            </div>
          ) : <div className="reading-meta">
            <span className="version-tag">当前版本 · V{novel.current_version}</span>
            <span>{novel.source_type === 'paste' ? '直接粘贴' : novel.source_type.toUpperCase() + ' 导入'}</span>
            {novel.origin !== 'original' && <span>{novel.origin === 'restore' ? '版本恢复' : '用户编辑'}</span>}
            <span>{novel.character_count.toLocaleString('zh-CN')} 字符</span>
            <span>更新于 {dateFormat.format(new Date(novel.updated_at))}</span>
          </div>}
          {outline && <ChapterPanel novel={novel} version={outline} fromHistory={mode === 'history'}
            busy={busy} setBusy={setBusy} onBack={() => setOutline(null)} />}
          {mode === 'read' && !outline && (
            <>
              {notice && <p className="revision-success" role="status">{notice}</p>}
              <article aria-label="小说正文" tabIndex={0} className="reading-text">{novel.content}</article>
              <div className="revision-actions">
                <button className="secondary chapters-trigger" onClick={() => {
                  setNotice('')
                  setOutline({ version_id: novel.version_id, version_number: novel.current_version,
                    character_count: novel.character_count })
                }}><Icon name="book" size={17} />章节目录</button>
                <button className="secondary" onClick={() => { setNotice(''); setMode('history') }}>
                  <Icon name="clock" size={17} />历史版本
                </button>
                <button className="primary" onClick={() => {
                  setDraft(novel.content)
                  setMode('edit')
                  setNotice('')
                }}><Icon name="edit" size={17} />编辑原文</button>
              </div>
            </>
          )}
          {mode === 'history' && (
            <div hidden={!!restoreTarget || !!outline}>
              <VersionHistory novel={novel} onBack={read} onRestore={setRestoreTarget} onChapters={setOutline} />
            </div>
          )}
          {restoreTarget && (
            <section className="restore-prompt" role="alertdialog" aria-labelledby="restore-title">
              <h3 id="restore-title">确认恢复 V{restoreTarget.version_number}？</h3>
              <p>将复制 V{restoreTarget.version_number} 的完整正文并新建
                <strong> V{novel.current_version + 1}</strong>。当前 V{novel.current_version} 和所有历史版本都会保留。</p>
              {error && <p className="form-error" role="alert">{error}</p>}
              <div className="revision-actions">
                <button autoFocus className="secondary" disabled={busy} onClick={cancelRestore}>取消恢复</button>
                <button className="primary" disabled={busy} onClick={submit}>
                  {busy ? '恢复中…' : '确认恢复'}
                </button>
              </div>
            </section>
          )}
          {mode === 'edit' && (
            <div className="revision-editor">
              <div className="revision-heading">
                <label htmlFor="draft-text">编辑原文</label>
                <span>{characterCount(draft)} 字符</span>
              </div>
              <textarea id="draft-text" autoFocus rows={10} disabled={busy} spellCheck={false}
                value={draft.replace(/\r\n?/g, '\n')} onChange={event => {
                  setDraft(mergeInput(draft, event.target.value))
                  setError('')
                }} />
              <label htmlFor="draft-note">版本说明 <span className="optional">选填 · 最多 200 字</span></label>
              <input id="draft-note" value={note} placeholder="例如，调整了结尾的对白" disabled={busy}
                onChange={event => { setNote(event.target.value); setError('') }} />
              {error && <p role="alert" className="form-error">{error}</p>}
              <div className="revision-actions">
                <span className="revision-help">新建 V{novel.current_version + 1}，保留旧稿</span>
                <button className="secondary" disabled={busy} onClick={read}>取消修改</button>
                <button className="primary" disabled={busy || draft === novel.content} onClick={submit}>
                  {busy ? '正在保存…' : '保存修改'}
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </NovelDialog>
  )
}
