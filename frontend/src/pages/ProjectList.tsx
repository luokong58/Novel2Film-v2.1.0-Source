import emptyArt from '../landscape.svg'
import { useState } from 'react'
import { listProjects } from '../api/projects'
import { CreateProjectDialog } from '../components/CreateProjectDialog'
import { Icon } from '../components/Icon'
import { ProjectCard, RequestState } from '../components/ProjectInfo'
import { useResource } from '../useResource'

export function ProjectList() {
  const { resource, reload } = useResource(listProjects)
  const [creating, setCreating] = useState(false)
  const [query, setQuery] = useState('')
  const [sort, setSort] = useState('updated')
  const projects = resource.status === 'ready' ? resource.data : []
  const filtered = projects.filter(p => p.name.toLowerCase().includes(query.trim().toLowerCase()))
  if (sort === 'name') filtered.sort((a, b) => a.name.localeCompare(b.name, 'zh-CN'))
  if (sort === 'created') filtered.sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at))

  function created() {
    setCreating(false)
    setQuery('')
    setSort('updated')
    reload()
  }

  return (
    <>
      <section className="hero">
        <h1>创作工作台</h1>
        <p>管理你的小说影视化项目，记录每一个改编构想。</p>
        <button className="primary" onClick={() => setCreating(true)}>
          <Icon name="plus" size={21} />新建项目
        </button>
      </section>

      <section aria-labelledby="projects-title" className="library">
        <div className="toolbar flex flex-wrap items-center justify-between gap-4">
          <h2 id="projects-title" className="flex items-center gap-3">
            我的项目
            {resource.status === 'ready' && <span className="count">{projects.length}</span>}
          </h2>
          {projects.length > 0 && (
            <div className="tools flex gap-3">
              <label className="search">
                <Icon name="search" />
                <input type="search" aria-label="搜索项目" placeholder="搜索项目名称"
                  value={query} onChange={event => setQuery(event.target.value)} />
              </label>
              <label className="sort">
                <Icon name="sort" />
                <select aria-label="项目排序" value={sort} onChange={event => setSort(event.target.value)}>
                  <option value="updated">最近更新</option>
                  <option value="created">最近创建</option>
                  <option value="name">项目名称</option>
                </select>
                <Icon name="down" size={15} />
              </label>
            </div>
          )}
        </div>
        {resource.status === 'loading' && <RequestState />}
        {resource.status === 'error' && <RequestState message={resource.message} retry={reload} />}
        {resource.status === 'ready' && projects.length === 0 && (
          <div className="notice empty">
            <img src={emptyArt} alt="" width="162" height="133" />
            <h3>还没有项目</h3>
            <p>点击「新建项目」，开始你的第一部作品。</p>
          </div>
        )}
        {projects.length > 0 && filtered.length === 0 && (
          <div className="notice">
            <p>没有找到匹配的项目</p>
            <button className="secondary" onClick={() => setQuery('')}>清除搜索</button>
          </div>
        )}
        {filtered.length > 0 && (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {filtered.map(project => <ProjectCard key={project.id} project={project} />)}
          </div>
        )}
      </section>
      {creating && <CreateProjectDialog onClose={() => setCreating(false)} onCreated={created} />}
    </>
  )
}
