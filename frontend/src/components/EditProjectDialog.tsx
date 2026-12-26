import { useEffect, useRef, useState, type FormEvent } from 'react'
import { updateProject } from '../api/projects'
import type { Project } from '../types'
import { descriptionLimit, nameLimit } from '../types'
import { Icon } from './Icon'

type Props = {
  project: Project
  onClose: () => void
  onUpdated: () => void
}

export function EditProjectDialog({ project, onClose, onUpdated }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const nameInput = useRef<HTMLInputElement>(null)
  const [name, setName] = useState(project.name)
  const [description, setDescription] = useState(project.description ?? '')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const element = dialog.current!
    element.showModal()
    nameInput.current?.focus()
    return () => element.close()
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    const title = name.trim()
    const note = description.trim()
    if (!title.replace(/[\u200b\ufeff]/gu, '').trim()) return setError('请输入项目名称，不能全为空白。')
    if ([...title].length > nameLimit) return setError('项目名称最多 100 个字符。')
    if ([...note].length > descriptionLimit) return setError('项目描述最多 1000 个字符。')
    setBusy(true)
    setError('')
    try {
      await updateProject(project.id, { name: title, description: note || null })
      onUpdated()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '保存失败，请重试。')
      setBusy(false)
    }
  }

  return (
    <dialog ref={dialog} aria-labelledby="edit-title" onCancel={event => {
      event.preventDefault()
      if (!busy) onClose()
    }}>
      <form onSubmit={submit} noValidate>
        <div className="flex items-center justify-between">
          <h2 id="edit-title">编辑项目信息</h2>
          <button type="button" className="icon-button" aria-label="关闭" disabled={busy} onClick={onClose}>
            <Icon name="close" size={21} />
          </button>
        </div>
        <label htmlFor="edit-project-name">项目名称 <span className="text-accent">*</span></label>
        <input id="edit-project-name" required ref={nameInput} value={name} disabled={busy}
          onChange={event => { setName(event.target.value); setError('') }} />
        <label htmlFor="edit-project-description">项目描述 <span className="optional">选填</span></label>
        <textarea id="edit-project-description" rows={4} value={description} disabled={busy}
          onChange={event => { setDescription(event.target.value); setError('') }} />
        <div className="counter">{[...description.trim()].length} / {descriptionLimit}</div>
        {error && <p className="form-error" role="alert">{error}</p>}
        <div className="actions flex justify-end gap-3">
          <button type="button" className="secondary" onClick={onClose} disabled={busy}>取消</button>
          <button type="submit" className="primary" disabled={busy}>{busy ? '保存中…' : '保存修改'}</button>
        </div>
      </form>
    </dialog>
  )
}
