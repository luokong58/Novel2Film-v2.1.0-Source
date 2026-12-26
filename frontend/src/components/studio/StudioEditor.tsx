import { useState } from 'react'
import { fields, labels, type Item, type Stage } from '../../api/studio'

// The form preserves the original refs and order. Raw JSON remains available for
// advanced users; the server independently validates every submitted row.
function parseForm(draft: string, stage: Stage, original: Item[]): Item[] | undefined {
  try {
    const rows = JSON.parse(draft)
    if (!Array.isArray(rows) || rows.length !== original.length ||
      !rows.every((row, i) =>
        row && typeof row === 'object' && row.ref === original[i].ref &&
        Object.keys(row).length === fields[stage].length + 1 &&
        fields[stage].every(key =>
          key === 'characters' ? Array.isArray(row[key]) && row[key].every((x: unknown) => typeof x === 'string')
          : key === 'seconds' ? typeof row[key] === 'number' || row[key] === ''
          : typeof row[key] === 'string',
        ))) return undefined
    return rows
  } catch {
    return undefined
  }
}

export function StudioEditor({ stage, original, sources, draft, change, busy, save, cancel }: {
  stage: Stage
  original: Item[]
  sources: Record<string, string>
  draft: string
  change: (draft: string) => void
  busy: boolean
  save: () => void
  cancel: () => void
}) {
  const [mode, setMode] = useState<'form' | 'json'>('form')
  const [index, select] = useState(0)
  const rows = parseForm(draft, stage, original)
  const row = rows?.[index]
  const [error, setError] = useState('')
  const invalid = rows?.some(item => fields[stage].some(key => {
    const v = item[key]
    if (key === 'characters') return (v as string[]).length > 40 || (v as string[]).some(s => !s.trim() || [...s.trim()].length > 4000)
    if (key === 'seconds') return typeof v !== 'number' || !Number.isInteger(v) || v < 1 || v > 15
    return typeof v !== 'string' || !v.trim() || [...v.trim()].length > 4000
  }))
  function update(key: string, value: Item[string]) {
    if (!rows) return
    change(JSON.stringify(rows.map((item, i) => i === index ? { ...item, [key]: value } : item), null, 2))
  }
  return (
    <div className="studio-editor">
      <div className="studio-toolbar">
        <button type="button" className={mode === 'form' ? 'selected' : ''} disabled={busy} onClick={() => {
          if (!rows) { setError('JSON 字段或引用不符合表单格式，请修正后切换。'); return }
          setError('')
          setMode('form')
        }}>表单编辑</button>
        <button type="button" className={mode === 'json' ? 'selected' : ''} disabled={busy} onClick={() => {setError('');setMode('json')}}>JSON 编辑</button>
      </div>
      {error && <p role="alert">{error}</p>}
      {mode === 'form' && row ? <>
        <label className="studio-field">编辑片段
          <select aria-label="编辑片段" value={index} onChange={e => select(Number(e.target.value))} disabled={busy}>
            {original.map((x, i) => <option key={x.ref} value={i}>片段 {i + 1} · {String(x.scene || x.shot || x.location).slice(0, 65)}</option>)}
          </select>
        </label>
        <details className="studio-reference">
          <summary>核对原文（只读）</summary>
          <small>{row.ref}</small>
          <p>{sources[row.ref]}</p>
        </details>
        <div className="studio-fields">
          {fields[stage].map(key => <label key={key} className="studio-field">
            {labels[key]}
            {key === 'seconds' ? <input aria-label={labels[key]} type="number" min={1} max={15} step={1} disabled={busy}
              value={String(row[key])} onChange={e => update(key, e.target.value === '' ? '' : Number(e.target.value))} />
              : key === 'characters' ? <textarea aria-label={labels[key]} className="studio-field-text" rows={3} disabled={busy}
                value={(row[key] as string[]).join('\n')} onChange={e => update(key, e.target.value === '' ? [] : e.target.value.split('\n'))}
                placeholder="每行一个人物，留空表示未提取" />
              : ['summary', 'world', 'relations', 'event', 'uncertainty', 'action', 'dialogue', 'visual', 'sound'].includes(key)
                ? <textarea aria-label={labels[key]} className="studio-field-text" rows={4} disabled={busy} value={String(row[key])} onChange={e => update(key, e.target.value)} />
                : <input aria-label={labels[key]} disabled={busy} value={String(row[key])} onChange={e => update(key, e.target.value)} />}
          </label>)}
        </div>
        {invalid && <p role="alert">请填写非空有效内容。每项最多 4000 字符，人物最多 40 个且每行非空，镜头时长为 1–15 的整数秒。</p>}
      </> : <textarea aria-label="阶段数据" value={draft} onChange={e => change(e.target.value || ' ')} disabled={busy} />}
      <div className="studio-toolbar">
        <button className="primary" disabled={busy || (mode === 'form' && (!rows || invalid))} onClick={save}>{busy ? '正在保存…' : '保存结果'}</button>
        <button disabled={busy} onClick={cancel}>取消编辑</button>
      </div>
      <small>保存会新增运行记录；上游修改会使下游结果过期。原文及历史运行记录不会被覆盖。</small>
    </div>
  )
}
