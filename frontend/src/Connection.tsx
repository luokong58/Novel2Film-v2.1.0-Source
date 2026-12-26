import { useEffect, useState } from 'react'
import { checkHealth, type HealthState } from './health'

const labels: Record<HealthState, string> = {
  checking: '正在检测连接',
  online: '后端已连接',
  offline: '无法连接后端',
  database: '数据库不可用',
  invalid: '接口响应异常',
  timeout: '连接超时',
}

const hints: Partial<Record<HealthState, string>> = {
  offline: '请重新检测连接。若仍然失败，请重启本地服务或桌面程序。',
  database: '后端已响应，请检查 SQLite 文件路径和访问权限。',
  invalid: '请检查本地服务版本。',
  timeout: '后端在 5 秒内没有响应，请稍后重试。',
}

export function Connection() {
  const [state, setState] = useState<HealthState>('checking')
  const [attempt, setAttempt] = useState(0)
  const checking = state === 'checking'

  useEffect(() => {
    let disposed = false
    let next: number
    let active: AbortController

    async function probe() {
      active = new AbortController()
      const timeout = window.setTimeout(() => active.abort(), 5000)
      const result = await checkHealth(active.signal)
      window.clearTimeout(timeout)
      if (disposed) return
      setState(result)
      next = window.setTimeout(probe, 15000)
    }

    void probe()
    return () => {
      disposed = true
      active.abort()
      window.clearTimeout(next)
    }
  }, [attempt])

  function recheck() {
    setState('checking')
    setAttempt((current) => current + 1)
  }

  return (
    <section aria-label="服务连接" className="connection">
      <div className="flex items-center gap-2">
        <div role="status" className="flex items-center gap-2.5">
          <span className="indicator" data-state={state} aria-hidden="true" />
          {labels[state]}
        </div>
        <button type="button" onClick={recheck} disabled={checking}
          aria-label="重新检测" title="重新检测" className="icon-button">
          <svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24"
            fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"
            strokeLinejoin="round" className={checking ? 'motion-safe:animate-spin' : ''}>
            <path d="M20 10a8 8 0 0 0-14-4l-2 3m0-5v5h5M4 14a8 8 0 0 0 14 4l2-3m0 5v-5h-5" />
          </svg>
        </button>
      </div>
      {hints[state] && <p className="hint">{hints[state]}</p>}
    </section>
  )
}
