import { useCallback, useState } from 'react'
import { getVersion, listVersions } from '../api/versions'
import type { NovelDetail, VersionSummary } from '../types'
import { useResource } from '../useResource'
import { Icon } from './Icon'
import { dateFormat, RequestState } from './ProjectInfo'
import { VersionDiff } from './VersionDiff'

type Restore = {
  onRestore: (target: VersionSummary) => void
  onChapters: (target: VersionSummary) => void
}
type Props = Restore & { novel: NovelDetail, onBack: () => void }

function source(v: VersionSummary) {
  if (v.origin === 'restore') return '版本恢复'
  if (v.origin === 'user_edit') return '用户编辑'
  return v.source_type === 'paste' ? '直接粘贴' : v.source_type.toUpperCase() + ' 导入'
}

function HistoricalText({ novel, version, onRestore, onChapters }: Restore & { novel: NovelDetail, version: VersionSummary }) {
  const load = useCallback((signal: AbortSignal) => getVersion(novel, version, signal), [novel, version])
  const { resource, reload } = useResource(load)
  if (resource.status === 'loading') return <p role="status">正在读取版本…</p>
  if (resource.status === 'error') return <RequestState message={resource.message} retry={reload} />
  return (
    <>
      <article aria-label="历史正文" tabIndex={0} className="reading-text">{resource.data}</article>
      <div className="revision-actions">
        <button className="secondary" onClick={() => onChapters(version)}>
          <Icon name="book" size={17} />查看章节
        </button>
        {!version.is_current && (
          <button className="secondary" onClick={() => onRestore(version)}>
            <Icon name="restore" size={17} />恢复此版本
          </button>
        )}
      </div>
    </>
  )
}

function Timeline({ rows, novel, onBack, onRestore, onChapters }: Props & { rows: VersionSummary[] }) {
  const [selected, setSelected] = useState(rows[0])
  const [comparing, setComparing] = useState(false)
  return (
    <div className="version-history">
      <div className="revision-heading">
        <button className="revision-link" onClick={comparing ? () => setComparing(false) : onBack}>
          <Icon name="back" size={16} />{comparing ? '返回历史版本' : '返回正文'}
        </button>
        {comparing ? <h3>版本对比</h3> : rows.length > 1 &&
          <button className="secondary compare-trigger" onClick={() => setComparing(true)}>版本对比</button>}
      </div>
      {comparing ? <VersionDiff rows={rows} novel={novel} selected={selected} /> : (
        <div className="version-layout">
          <aside aria-label="历史版本">
            <h3>历史版本 <span>{rows.length}</span></h3>
            <div className="version-list">
              {rows.map(v => (
                <button key={v.version_id} aria-pressed={selected.version_id === v.version_id}
                  onClick={() => setSelected(v)}>
                  <b>V{v.version_number}</b>{v.is_current && <span className="version-tag">当前</span>}
                  <span>{source(v)}</span>
                  <time dateTime={v.created_at}>{dateFormat.format(new Date(v.created_at))}</time>
                </button>
              ))}
            </div>
          </aside>
          <section className="version-view">
            <h3>V{selected.version_number} · {source(selected)}</h3>
            <div className="reading-meta">
              <span>{selected.character_count.toLocaleString('zh-CN')} 字符</span>
              <time dateTime={selected.created_at}>{dateFormat.format(new Date(selected.created_at))}</time>
            </div>
            <p className="version-note">版本说明　{selected.note}</p>
            <div className="version-hash">SHA-256 <code>{selected.content_hash}</code></div>
            <HistoricalText key={selected.version_id} novel={novel} version={selected} onRestore={onRestore} onChapters={onChapters} />
          </section>
        </div>
      )}
    </div>
  )
}

export function VersionHistory(props: Props) {
  const load = useCallback((signal: AbortSignal) => listVersions(props.novel, signal), [props.novel])
  const { resource, reload } = useResource(load)
  if (resource.status === 'loading') return <p role="status">正在读取历史版本…</p>
  if (resource.status === 'error') return <RequestState message={resource.message} retry={reload} />
  if (resource.data[0].version_id !== props.novel.version_id) {
    return <p className="form-error" role="alert">其他页面已保存新版本，请关闭后重新打开小说。</p>
  }
  return <Timeline {...props} rows={resource.data} />
}
