import { useCallback, useRef, useState } from 'react'
import { confirmTxt, previewTxt } from '../api/novels'
import { novelTitleLimit, txtEncodings, type TxtChoice } from '../types'
import { useResource } from '../useResource'
import { Icon } from './Icon'
import { NovelDialog } from './NovelDialogs'

type PickerProps = { onSelect: (file: File) => void, replace?: boolean, disabled?: boolean }

export function TxtFileButton({ onSelect, replace, disabled }: PickerProps) {
  const picker = useRef<HTMLInputElement>(null)
  return (
    <>
      <button type="button" className={replace ? 'txt-change' : 'secondary'} disabled={disabled}
        onClick={() => picker.current?.click()}>
        {!replace && <Icon name="upload" size={17} />}{replace ? '重新选择' : '上传 TXT'}
      </button>
      <input className="txt-picker" type="file" accept=".txt" ref={picker} hidden
        aria-label="选择 TXT 文件" disabled={disabled} onChange={event => {
          const file = event.currentTarget.files?.[0]
          event.currentTarget.value = ''
          if (file) onSelect(file)
        }} />
    </>
  )
}

type Props = { projectId: string, initialFile: File, onClose: () => void, onSaved: () => void }

export function TxtImportDialog({ projectId, initialFile, onClose, onSaved }: Props) {
  const [file, setFile] = useState(initialFile)
  const [choice, setChoice] = useState<TxtChoice>('auto')
  const [title, setTitle] = useState(initialFile.name.slice(0, -4))
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(async (signal: AbortSignal) => ({
    file, choice, result: await previewTxt(projectId, file, choice, signal),
  }), [projectId, file, choice])
  const { resource, reload } = useResource(load)
  // Never enable confirmation with the previous preview while a new effect starts.
  const preview = resource.status === 'ready' && resource.data.file === file && resource.data.choice === choice
    ? resource.data.result : null

  const guessed = preview && !preview.has_bom && choice === 'auto'

  function select(next: File) {
    setError('')
    setFile(next)
    setTitle(next.name.slice(0, -4))
    setChoice('auto')
  }

  async function save() {
    if (!preview || saving) return
    const name = title.trim()
    if (!name.replace(/[\u200b\ufeff]/gu, '').trim() || [...name].length > novelTitleLimit) {
      return setError(`请输入 1–${novelTitleLimit} 个字符的小说名称。`)
    }
    setError('')
    setSaving(true)
    try {
      await confirmTxt(projectId, file, preview, name)
      onSaved()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : '保存失败，请重试。')
      setSaving(false)
    }
  }

  return (
    <NovelDialog title="导入 TXT 小说" onClose={onClose} busy={saving}>
      <div className="txt-file">
        <span className="book-icon"><Icon name="page" size={22} /></span>
        <div>
          <strong>{file.name}</strong>
          <span>{file.size.toLocaleString('zh-CN')} 字节</span>
        </div>
        <TxtFileButton replace onSelect={select} disabled={saving} />
      </div>
      <div className="txt-fields">
        <label>小说名称
          <input value={title} disabled={saving} placeholder="输入作品名称"
            onChange={event => { setTitle(event.target.value); setError('') }} />
        </label>
        <label>文件编码
          <select value={choice} disabled={saving} onChange={event => {
            setError('')
            setChoice(event.target.value as TxtChoice)
          }}>
            <option value="auto">自动识别</option>
            {Object.entries(txtEncodings).map(([value, label]) =>
              <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
      </div>
      {resource.status === 'loading' && <p className="txt-state" role="status">正在读取文件并识别编码…</p>}
      {resource.status === 'error' && <p className="form-error" role="alert">{resource.message}</p>}
      {preview && (
        <>
          <div className="txt-state" role="status">
            <span className="txt-ready">解析成功</span>
            <span className={guessed ? 'txt-estimate' : undefined}>
              {txtEncodings[preview.encoding]}{preview.has_bom ? ' BOM' : ''}
              {guessed && ' · 推测结果，请核对'}
            </span>
            <span>{preview.character_count.toLocaleString('zh-CN')} 字符</span>
          </div>
          <article aria-label="正文预览" tabIndex={0} className="reading-text txt-preview">{preview.content}</article>
          <p className="txt-note">{guessed
            ? '文件无 BOM，可能有多种解码方式。若中文显示异常，请切换文件编码，尝试 GBK、GB18030 或 UTF-16 LE / BE。'
            : '请核对正文与段落。确认后将作为独立小说保存，保留已有原文。'}</p>
        </>
      )}
      {error && <p role="alert" className="form-error">{error}</p>}
      <div className="actions flex flex-wrap justify-end gap-3">
        {(resource.status === 'error' || error) &&
          <button className="txt-change mr-auto" disabled={saving}
            onClick={() => { setError(''); reload() }}>重新预览</button>}
        <button className="secondary" disabled={saving} onClick={onClose}>取消</button>
        <button className="primary" disabled={!preview || saving} onClick={save}>
          {saving ? '正在保存…' : '确认导入'}
        </button>
      </div>
    </NovelDialog>
  )
}
