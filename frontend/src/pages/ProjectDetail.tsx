import { useCallback, useState } from 'react'
import { getProject } from '../api/projects'
import { Icon } from '../components/Icon'
import { ConfirmDeleteDialog } from '../components/ConfirmDeleteDialog'
import { EditProjectDialog } from '../components/EditProjectDialog'
import { ProjectTimes, RequestState } from '../components/ProjectInfo'
import { MediaLibrary } from '../components/MediaLibrary'
import { NovelLibrary } from '../components/NovelLibrary'
import { useResource } from '../useResource'

export function ProjectDetail({ id }: { id: string }) {
  const load = useCallback((signal: AbortSignal) => getProject(id, signal), [id])
  const { resource, reload } = useResource(load)
  const [editing, setEditing] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [media, setMedia] = useState(false)
  return (
    <>
      <a className="back" href="/"><Icon name="back" />返回项目首页</a>
      {resource.status === 'loading' && <RequestState />}
      {resource.status === 'error' && <RequestState message={resource.message} retry={reload} />}
      {resource.status === 'ready' && (
        <article className="detail">
          <header className="hero">
            <div className="eyebrow"><Icon name="film" />项目详情</div>
            <h1>{resource.data.name}</h1>
            <ProjectTimes project={resource.data} />
            <div className="detail-actions">
              <button className="secondary" onClick={() => setMedia(true)}><Icon name="film" size={17} />媒体素材库</button>
              <button className="secondary" onClick={() => setEditing(true)}>
                <Icon name="edit" size={17} />编辑项目
              </button>
              <button className="danger-outline" onClick={() => setDeleting(true)}>
                <Icon name="trash" size={17} />删除项目
              </button>
            </div>
          </header>
          <div className="detail-grid">
            <NovelLibrary projectId={resource.data.id} onSaved={reload} />
            <section className="description">
              <h2 className="flex items-center gap-2.5"><Icon name="page" size={21} />项目描述</h2>
              <p>{resource.data.description ?? '暂无描述'}</p>
            </section>
          </div>
        </article>
      )}
      {resource.status === 'ready' && media && <MediaLibrary project={resource.data.id} close={() => setMedia(false)} />}
      {resource.status === 'ready' && editing && (
        <EditProjectDialog project={resource.data} onClose={() => setEditing(false)} onUpdated={() => {
          setEditing(false)
          reload()
        }} />
      )}
      {resource.status === 'ready' && deleting && (
        <ConfirmDeleteDialog projectId={resource.data.id} projectName={resource.data.name}
          onClose={() => setDeleting(false)} onDeleted={() => window.location.assign('/')} />
      )}
    </>
  )
}
