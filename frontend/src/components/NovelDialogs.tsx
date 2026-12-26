import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { createNovel } from '../api/novels'
import { novelTitleLimit } from '../types'
import { Icon } from './Icon'

type DialogProps = {
  title: string
  children: ReactNode
  busy?: boolean
  onClose: () => void
}

export function NovelDialog({ title, busy, onClose, children }: DialogProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const element = dialog.current!
    element.showModal()
    element.querySelector<HTMLInputElement>('input:not([hidden])')?.focus()
    return () => element.close()
  }, [])

  return (
    <dialog className="novel-dialog" ref={dialog} aria-labelledby="novel-dialog-title"
      onCancel={event => { event.preventDefault(); if (!busy) onClose() }}>
      <div className="flex items-center justify-between gap-4">
        <h2 id="novel-dialog-title">{title}</h2>
        <button type="button" className="icon-button shrink-0" disabled={busy}
          onClick={onClose} aria-label="关闭"><Icon name="close" size={20} /></button>
      </div>
      {children}
    </dialog>
  )
}

type Props = { projectId: string, onClose: () => void }

export function AddNovelDialog({ projectId, onClose, onSaved }: Props & { onSaved: () => void }) {
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const name = title.trim()
    if (!name.replace(/[\u200b\ufeff]/gu, '').trim() || [...name].length > novelTitleLimit) {
      return setError(`请输入 1–${novelTitleLimit} 个字符的小说名称。`)
    }
    if (!content.replace(/[\u200b\ufeff]/gu, '').trim()) return setError('请粘贴小说正文，不能全为空白。')
    setBusy(true)
    setError('')
    try {
      await createNovel(projectId, name, content)
      onSaved()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '保存失败，请重试。')
      setBusy(false)
    }
  }

  return (
    <NovelDialog title="添加小说" busy={busy} onClose={onClose}>
      <form noValidate onSubmit={submit}>
        <label htmlFor="novel-title">小说名称</label>
        <input id="novel-title" required placeholder="输入作品名称" value={title}
          disabled={busy} onChange={e => { setTitle(e.target.value); setError('') }} />
        <label htmlFor="novel-text">小说正文</label>
        <textarea id="novel-text" required rows={9} disabled={busy} value={content}
          spellCheck={false} placeholder="在这里粘贴原文，保留段落和空行…"
          onChange={e => { setContent(e.target.value); setError('') }} />
        <div className="counter flex flex-wrap justify-between gap-2">
          <span>将作为独立小说保存到本机 · V1</span>
          <span>{[...content].length.toLocaleString('zh-CN')} 字符</span>
        </div>
        {error && <p role="alert" className="form-error">{error}</p>}
        <div className="actions flex justify-end gap-3">
          <button className="secondary" type="button" disabled={busy} onClick={onClose}>取消</button>
          <button className="primary" disabled={busy} type="submit">{busy ? '保存中…' : '保存原文'}</button>
        </div>
      </form>
    </NovelDialog>
  )
}
