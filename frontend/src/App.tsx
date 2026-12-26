import { Connection } from './Connection'
import { Icon } from './components/Icon'
import { healthPath } from './health'
import { ProjectDetail } from './pages/ProjectDetail'
import { ProjectList } from './pages/ProjectList'

export function App() {
  // Normal links keep browser history, refresh and deep links working without a router dependency.
  const path = window.location.pathname
  const project = /^\/projects\/([^/]+)\/?$/.exec(path)

  return (
    <div className="flex min-h-svh flex-col">
      <header className="topbar">
        <div className="frame flex items-center justify-between gap-4">
          <a href="/" className="brand inline-flex items-center gap-2.5">
            <img src="/logo.svg" alt="" width="34" height="34" />
            Novel2Film
          </a>
          <Connection />
        </div>
      </header>
      <main className="frame flex-1">
        {path === '/' ? <ProjectList /> : project ? <ProjectDetail id={project[1]} /> : (
          <div className="notice"><h1>未找到页面</h1><a className="back" href="/">返回项目首页</a></div>
        )}
      </main>
      <footer className="frame flex items-center justify-between">
        <span className="inline-flex items-center gap-2"><Icon name="computer" size={16} />本地模式 · v2.1.0</span>
        <a href={healthPath} target="_blank" rel="noopener noreferrer"
          aria-label="查看健康检查原始响应，在新标签页打开"
          className="inline-flex items-center gap-1 font-mono hover:text-accent">
          GET {healthPath}<Icon name="external" size={15} />
        </a>
      </footer>
    </div>
  )
}
