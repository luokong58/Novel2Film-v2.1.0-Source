import { useState } from 'react'
import type { NovelSummary } from '../../types'
import { downloadBlob, exportFormats, fetchExport, type ExportKind, type StudioData } from '../../api/studio'

export function StudioExports({ novel, data, busy, lock, onError }: {
  novel: NovelSummary
  data: StudioData
  busy: boolean
  lock: (value: boolean) => void
  onError: (message: string) => void
}) {
  const [includeSource, setInclude] = useState(false)
  const [active, setActive] = useState<ExportKind>()
  const [message, setMessage] = useState('')
  async function exportFile(kind: ExportKind) {
    setActive(kind); lock(true); setMessage(''); onError('')
    try {
      const blob = await fetchExport(novel, data, kind, includeSource)
      downloadBlob(blob, exportFormats[kind].filename)
      setMessage('已准备下载 ' + exportFormats[kind].filename)
    } catch (e) {
      onError(String(e))
    } finally {
      setActive(undefined); lock(false)
    }
  }
  return <div className="studio-exports">
    <h3>制作成果导出</h3>
    <label className="studio-check">
      <input type="checkbox" checked={includeSource} disabled={busy} onChange={e => setInclude(e.target.checked)} />
      附带原文片段
    </label>
    {(Object.keys(exportFormats) as ExportKind[]).map(kind => {
      const format = exportFormats[kind]
      const ready = data.stages[format.stage].status === 'success'
      return <button key={kind} disabled={busy || !ready} onClick={() => exportFile(kind)}>
        {active === kind ? '正在导出…' : format.label}{!ready && ' · 待完成'}
      </button>
    })}
    <small>仅导出最新有效产物，保留来源和引用。视频提示词为手动创作草稿，不调用生成平台；生成字段可能包含原文，外发前请核对。</small>
    {message && <p role="status">{message}</p>}
  </div>
}
