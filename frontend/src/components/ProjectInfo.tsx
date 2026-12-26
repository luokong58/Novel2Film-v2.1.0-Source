import type { Project } from '../types'
import { Icon } from './Icon'

export const dateFormat = new Intl.DateTimeFormat('zh-CN', {
  year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
  hourCycle: 'h23',
})

export function ProjectTimes({ project }: { project: Project }) {
  return (
    <dl className="times">
      <div>
        <dt><Icon name="calendar" size={15} />创建时间</dt>
        <dd><time dateTime={project.created_at}>{dateFormat.format(new Date(project.created_at))}</time></dd>
      </div>
      <div>
        <dt><Icon name="clock" size={15} />更新时间</dt>
        <dd><time dateTime={project.updated_at}>{dateFormat.format(new Date(project.updated_at))}</time></dd>
      </div>
    </dl>
  )
}

export function ProjectCard({ project }: { project: Project }) {
  return (
    <a className="project-card" href={'/projects/' + encodeURIComponent(project.id)}>
      <div className="flex items-center justify-between">
        <span className="card-icon"><Icon name="film" size={23} /></span>
        <Icon name="arrow" size={20} />
      </div>
      <h3 className="line-clamp-2" title={project.name}>{project.name}</h3>
      <p className="line-clamp-2">{project.description ?? '暂无描述'}</p>
      <ProjectTimes project={project} />
    </a>
  )
}

export function RequestState({ message, retry }: { message?: string, retry?: () => void }) {
  if (!message) {
    return <div className="notice" role="status"><span className="loader" />正在加载项目…</div>
  }
  return (
    <div className="notice" role="alert">
      <Icon name="alert" size={28} />
      <p>{message}</p>
      <button className="secondary" onClick={retry}>重新加载</button>
    </div>
  )
}
