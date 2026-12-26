import { useCallback, useState } from 'react'
import { compareVersions } from '../api/versions'
import type { DiffBlock, NovelDetail, VersionSummary } from '../types'
import { useResource } from '../useResource'
import { RequestState } from './ProjectInfo'

type Props = { novel: NovelDetail, rows: VersionSummary[], selected: VersionSummary }

function Block({ block, endings }: { block: DiffBlock, endings: boolean }) {
  const show = (text: string) => endings
    ? text.replace(/\r\n|\r|\n/g, s => (s === '\r\n' ? '⟨CRLF⟩' : s === '\r' ? '⟨CR⟩' : '⟨LF⟩') + s)
    : text
  if (block.kind === 'equal') {
    if (block.before.length <= 400) return <pre className="diff-context">{show(block.before)}</pre>
    return <details><summary>展开未改动段落</summary><pre>{show(block.before)}</pre></details>
  }
  return (
    <div className={'diff-block diff-' + block.kind}>
      {block.kind === 'replace' && <strong>修改</strong>}
      {block.before && <div className="diff-old">
        <span>{block.kind === 'replace' ? '改前' : '删除'}</span><pre>{show(block.before)}</pre>
      </div>}
      {block.after && <div className="diff-new">
        <span>{block.kind === 'replace' ? '改后' : '新增'}</span><pre>{show(block.after)}</pre>
      </div>}
    </div>
  )
}

function Result({ novel, from, to }: { novel: NovelDetail, from: string, to: string }) {
  const load = useCallback((signal: AbortSignal) => compareVersions(novel, from, to, signal), [novel, from, to])
  const { resource, reload } = useResource(load)
  const [endings, setEndings] = useState(false)
  if (resource.status === 'loading') return <p role="status">正在对比正文…</p>
  if (resource.status === 'error') return <RequestState message={resource.message} retry={reload} />
  const { blocks, coarse } = resource.data
  const changes = blocks.filter(b => b.kind !== 'equal').length
  if (!changes) return <p role="status" className="no-diff">两个版本正文完全一致。</p>
  return (
    <>
      <div className="revision-heading">
        <span>{changes} 处差异{coarse ? ' · 长文本已合并展示差异' : ''}</span>
        <button className="revision-link" aria-pressed={endings}
          onClick={() => setEndings(!endings)}>{endings ? '隐藏换行符' : '显示换行符'}</button>
      </div>
      <section className="diff-text" aria-label="版本差异" tabIndex={0}>
        {blocks.map((b, i) => <Block block={b} endings={endings} key={i} />)}
      </section>
    </>
  )
}

export function VersionDiff({ novel, rows, selected }: Props) {
  const [from, setFrom] = useState((selected.is_current ? rows[1] : selected).version_id)
  const [to, setTo] = useState(rows[0].version_id)
  const options = rows.map(v => (
    <option value={v.version_id} key={v.version_id}>V{v.version_number}{v.is_current ? ' · 当前' : ''}</option>
  ))
  return (
    <div className="version-compare">
      <div className="diff-selectors">
        <label>对比起点<select value={from} onChange={e => setFrom(e.target.value)}>{options}</select></label>
        <button className="icon-button" aria-label="交换版本" onClick={() => { setFrom(to); setTo(from) }}>⇄</button>
        <label>对比终点<select value={to} onChange={e => setTo(e.target.value)}>{options}</select></label>
      </div>
      {from === to ? <p className="no-diff">请选择两个不同的版本。</p>
        : <Result key={from + to} novel={novel} from={from} to={to} />}
    </div>
  )
}
