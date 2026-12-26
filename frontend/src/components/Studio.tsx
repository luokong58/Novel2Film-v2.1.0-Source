import { Animatic } from './Animatic'
import { VideoWorkshop } from './VideoWorkshop'
import { useEffect, useState, useRef } from 'react'
import type { NovelSummary } from '../types'
import './studio.css'

import { StudioEditor } from './studio/StudioEditor'
import { StudioExports } from './studio/StudioExports'
import { names, stages as keys, labels, studioPath, studioRequest, downloadBlob, type Stage as K, type StudioData as Data, type Provider } from '../api/studio'

export function Studio({
  novel,
  close,
}: {
  novel: NovelSummary
  close: () => void
}) {
  const modal = useRef<HTMLDialogElement>(null)
  const [workshop,setWorkshop]=useState(false)
  const [data, setData] = useState<Data>(),
    [providers, setProviders] = useState<Provider[]>([])
  const [tab, select] = useState<K>('analysis'),
    [busy, setBusy] = useState(false),
    [error, setError] = useState('')
  const [style, setStyle] = useState('写实电影 · 自然光'),
    [draft, edit] = useState(''),
    [choices, choose] = useState({
      analysis: 'mock',
      script: 'mock',
      shots: 'mock',
    })
  const base = studioPath(novel)
  const [editBase, setEditBase] = useState<{ expected: number; revision: number }>()
  function call<T>(path: string, body?: unknown) {
    return studioRequest<T>(novel, path, body)
  }
  async function load() {
    setError('')
    setBusy(true)
    try {
      setProviders(await call<Provider[]>('/api/settings/providers'))
      setData(await call<Data>(base))
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }
  useEffect(() => {
    modal.current?.showModal()
    void load()
  }, [])
  const row = data?.stages[tab]
  async function run(list: K[], save = false) {
    if (!data) return
    const cloud = list.filter(
      (k) => !['auto', 'mock', 'local'].includes(choices[k]),
    )
    if (
      !save &&
      cloud.length &&
      !confirm(
        '将向 ' +
          cloud.map((k) => choices[k]).join('、') +
          ' 发送原文和阶段数据，可能产生费用。确认运行？',
      )
    )
      return
    setBusy(true)
    setError('')
    let d = data
    try {
      const changes = save ? JSON.parse(draft) : null
      if (save && (!Array.isArray(changes) || !editBase)) {
        throw Error('编辑结果必须是 JSON 数组。')
      }
      for (const stage of list) {
        select(stage)
        d = await call<Data>(base, {
          stage,
          expected: save && editBase ? editBase.expected : d.expected,
          revision: save && editBase ? editBase.revision : d.revision,
          style,
          provider: choices[stage],
          consent: !save && cloud.includes(stage),
          edit: changes,
        })
        if (!save) setData(d)
        if (d.stages[stage].status !== 'success')
          throw Error(
            '生成失败或已过期。请核对渠道、输入长度和输出结构后重试。',
          )
        setData(d)
        edit('')
        setEditBase(undefined)
      }
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }
  function download() {
    downloadBlob(new Blob([JSON.stringify({ novel, ...data }, null, 2)], {
      type: 'application/json',
    }), 'Novel2Film-V' + novel.current_version + '.json')
  }
  function startEdit() {
    if (!row || !data) return
    setEditBase({ expected: data.expected, revision: data.revision })
    edit(JSON.stringify(row.output, null, 2))
    setError('')
  }
  function cancelEdit() {
    if (!confirm('放弃未保存修改？')) return
    edit('')
    setEditBase(undefined)
    setError('')
  }
  function leave() {
    if (!busy && (!draft || confirm('放弃未保存修改？'))) close()
  }
  return (
    <dialog
      className="studio"
      ref={modal}
      onCancel={(e) => {
        e.preventDefault()
        leave()
      }}
    >
      <header>
        <div>
          <small>创作工作台　/　原文 V{novel.current_version}</small>
          <h2>{novel.title}</h2>
        </div>
        <button disabled={busy} onClick={leave}>
          关闭工作台
        </button>
      </header>
      {error && (
        <p role="alert">
          {error} {!draft
            ? <button onClick={load} disabled={busy}>刷新状态</button>
            : <span> 草稿已保留。若版本冲突，请在 JSON 编辑中复制草稿，再取消编辑并刷新。</span>}
        </p>
      )}
      {!data ? (
        '加载中…'
      ) : !data.current ? (
        '原稿已更新，请重新打开项目。'
      ) : !data.revision ? (
        <button
          onClick={async () => {
            try {
              await call(base.replace(/\/studio$/, '') + '/chapters', {})
              await load()
            } catch (e) {
              setError(String(e))
            }
          }}
        >
          为旧稿生成章节
        </button>
      ) : (
        <section>
          <aside>
            {keys.map((k) => (
              <div key={k}>
                <button
                  disabled={busy || !!draft}
                  className={tab === k ? 'selected' : ''}
                  onClick={() => select(k)}
                >
                  {names[k]}　{labels[data.stages[k].status]}
                </button>
                <select
                  disabled={busy}
                  aria-label={names[k] + '渠道'}
                  value={choices[k]}
                  onChange={(e) => choose({ ...choices, [k]: e.target.value })}
                >
                  <option value="auto">自动 · 本地优先</option>
                  {providers.map((p) => (
                    <option
                      key={p.name}
                      disabled={!p.configured}
                      value={p.name}
                    >
                      {p.name} · {p.configured ? p.model : '未配置'}
                    </option>
                  ))}
                </select>
              </div>
            ))}
            <label>
              改编要求与风格
              <input
                disabled={busy}
                value={style}
                maxLength={150}
                onChange={(e) => setStyle(e.target.value)}
              />
            </label>
            <button
              className="primary"
              disabled={busy || !!draft}
              onClick={() => run(keys)}
            >
              {busy ? '正在处理' + names[tab] : '运行全部'}
            </button>
            <small>Mock 仅作规则演示。自动模式不调用云端。</small>
            <button disabled={busy || !!draft} onClick={download}>
              导出 JSON
            </button>
            <StudioExports novel={novel} data={data} busy={busy || !!draft} lock={setBusy} onError={setError} />
            <details>
              <summary>运行历史</summary>
              {data.history.map((r) => (
                <p key={r.id}>
                  #{r.id} {names[r.stage]} · {labels[r.status]} ·{' '}
                  {r.channel.model} · {new Date(r.started).toLocaleString()}
                </p>
              ))}
            </details>
          </aside>
          <article>
            <header>
              <h2>{names[tab]}</h2>
              <button disabled={busy || !!draft} onClick={() => run([tab])}>
                运行本阶段
              </button>
            </header>
            {row && (
              <>
                <small>
                  {row.channel.model} {row.channel.reason}{' '}
                  {row.channel.edited ? '· 用户修订' : ''} ·{' '}
                  {labels[row.status]} {row.channel.failure}
                </small>
                {row.status === 'success' && !draft && (
                  <button
                    disabled={busy}
                    onClick={startEdit}
                  >
                    编辑结果
                  </button>
                )}
                {tab === 'shots' && row.status === 'success' && !draft && (
                  <>
                    <p className="studio-metrics">{row.output.length} 个镜头 · 预计总时长 {row.output.reduce((sum, item) => sum + Number(item.seconds), 0)} 秒</p>
                    <Animatic shots={row.output} lock={setBusy} />
                    <button disabled={busy} onClick={()=>setWorkshop(true)}>进入影视制作</button>
                  </>
                )}
                {draft ? (
                  <StudioEditor stage={tab} original={row.output} sources={data.sources} draft={draft}
                    change={edit} busy={busy} save={() => void run([tab], true)} cancel={cancelEdit} />
                ) : (
                  row.output.map((item, i) => (
                    <div className="take" key={item.ref}>
                      <small>片段 {i + 1}</small>
                      {Object.entries(item).map(([k, v]) =>
                        k === 'ref' ? null : (
                          <p key={k}>
                            <b>{labels[k]}</b>
                            {Array.isArray(v) ? v.join('、') || '未提取' : v}
                          </p>
                        ),
                      )}
                      <details>
                        <summary>原文对照 · 片段 {i + 1}</summary>
                        <small>{item.ref}</small>
                        <p>
                          {data.sources[item.ref] ?? '原文分段已变化，请重跑'}
                        </p>
                        {keys
                          .filter(
                            (k) =>
                              k !== tab &&
                              data.stages[k].status === 'success' &&
                              row.status === 'success',
                          )
                          .map((k) => {
                            const linked = data.stages[k].output.find(
                              (x) => x.ref === item.ref,
                            )
                            return (
                              linked && (
                                <p key={k}>
                                  <b>{names[k]}</b>
                                  {[
                                    linked.event,
                                    linked.scene,
                                    linked.action,
                                    linked.dialogue,
                                    linked.shot,
                                    linked.visual,
                                  ]
                                    .filter(Boolean)
                                    .join(' · ')}
                                </p>
                              )
                            )
                          })}
                      </details>
                    </div>
                  ))
                )}
                {!row.output.length && (
                  <p>
                    可运行全部阶段，或先从小说理解开始。每次生成会留下独立记录。
                  </p>
                )}
              </>
            )}
          </article>
        </section>
      )}
      {workshop && data && <VideoWorkshop novel={novel} data={data} close={()=>setWorkshop(false)} />}
    </dialog>
  )
}
