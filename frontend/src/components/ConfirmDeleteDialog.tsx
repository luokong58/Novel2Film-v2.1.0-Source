import { useCallback, useEffect, useRef, useState } from 'react'
import { deleteProject } from '../api/projects'
import { listMedia } from '../api/media'
import { listNovels } from '../api/novels'
import { useResource } from '../useResource'
import { Icon } from './Icon'

type Props = {
  projectName: string
  projectId: string
  onClose: () => void
  onDeleted: () => void
}

export function ConfirmDeleteDialog({ projectName, projectId, onClose, onDeleted }: Props) {
  const load = useCallback((signal: AbortSignal) => Promise.all([listNovels(projectId, signal), listMedia(projectId, signal)]).then(([novels, media]) => ({novels, media})), [projectId])
  const { resource, reload } = useResource(load)
  const dialog = useRef<HTMLDialogElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    const element = dialog.current!
    element.showModal()
    return () => element.close()
  }, [])

  async function confirm() {
    if (busy || resource.status !== 'ready') return
    setBusy(true)
    setError('')
    try {
      await deleteProject(projectId, resource.data.novels.length, resource.data.media.length)
      onDeleted()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '删除失败，请重试。')
      setBusy(false)
    }
  }

  return (
    <dialog ref={dialog} aria-labelledby="delete-title" onCancel={event => {
      event.preventDefault()
      if (!busy) onClose()
    }}>
      <div className="flex items-center justify-between">
        <h2 id="delete-title">删除项目</h2>
        <button type="button" className="icon-button" aria-label="关闭" disabled={busy} onClick={onClose}>
          <Icon name="close" size={21} />
        </button>
      </div>
      <p className="delete-warning">确定删除项目 <strong>{projectName}</strong> 吗？此操作不可撤销。</p>
      {resource.status === 'loading' && <p className="delete-note">正在核对关联的原文…</p>}
      {resource.status === 'error' && (
        <p role="alert" className="form-error">{resource.message} <button onClick={reload}>重新核对</button></p>
      )}
      {resource.status === 'ready' && (
        <p className="delete-note">
          {resource.data.novels.length
            ? `确认后将永久删除该项目及其 ${resource.data.novels.length} 部小说的全部版本，包括原始正文。请先备份。`
            : '该项目没有小说，确认后将永久删除项目信息。'}
          {resource.data.media.length > 0 && ` 同时永久删除 ${resource.data.media.length} 个媒体素材和全部关联视频任务。`}
        </p>
      )}
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="actions flex justify-end gap-3">
        <button type="button" className="secondary" onClick={onClose} disabled={busy}>取消</button>
        <button type="button" className="danger" onClick={confirm} disabled={busy || resource.status !== 'ready'}>
          {busy ? '删除中…' : '确认删除'}
        </button>
      </div>
    </dialog>
  )
}
