import {Studio} from "./Studio"
import type {NovelSummary} from "../types"
import {Documents} from "./Documents"
import { useCallback, useState } from 'react'
import { listNovels } from '../api/novels'
import { useResource } from '../useResource'
import { TxtFileButton, TxtImportDialog } from './TxtImportDialog'
import { Icon } from './Icon'
import { ReadNovelDialog } from './NovelReader'
import { AddNovelDialog } from './NovelDialogs'
import { dateFormat, RequestState } from './ProjectInfo'

export function NovelLibrary({ projectId, onSaved }: { projectId: string, onSaved: () => void }) {
  const load = useCallback((signal: AbortSignal) => listNovels(projectId, signal), [projectId])
  const { resource, reload } = useResource(load)
  const [file, setFile] = useState<File | null>(null)
  const [adding, setAdding] = useState(false)
  const [work,setWork]=useState<NovelSummary>()
  const [reading, setReading] = useState<string | null>(null)

  return (
    <section className="novels" aria-labelledby="novels-title">
      <div className="novels-top">
        <h2 id="novels-title" className="flex items-center gap-2.5">
          小说原文
          {resource.status === 'ready' && <span className="count">{resource.data.length}</span>}
        </h2>
        <div className="flex flex-wrap gap-2">
          <Documents project={projectId} done={onSaved}/>
          <TxtFileButton onSelect={setFile} />
          <button className="primary" onClick={() => setAdding(true)}>
            <Icon name="plus" />添加小说
          </button>
        </div>
      </div>
      {resource.status === 'loading' && <RequestState />}
      {resource.status === 'error' && <RequestState message={resource.message} retry={reload} />}
      {resource.status === 'ready' && resource.data.length === 0 && (
        <div className="novels-empty">
          <span className="book-icon"><Icon name="book" size={29} /></span>
          <h3>还没有小说原文</h3>
          <p>上传 TXT 文件，或点击「添加小说」粘贴原文。</p>
        </div>
      )}
      {resource.status === 'ready' && resource.data.length > 0 && (
        <ul>
          {resource.data.map(novel => (
            <li key={novel.id}>
              <button className="novel-row" onClick={() => setReading(novel.id)}>
                <span className="book-icon"><Icon name="book" size={22} /></span>
                <span className="novel-info">
                  <span className="novel-name">{novel.title}</span>
                  <span className="version-tag">V{novel.current_version}</span>
                  <span className="novel-meta">
                    <span>{novel.source_type === 'paste' ? '直接粘贴' : novel.source_type.toUpperCase() + ' 导入'}</span>
                    <span>{novel.character_count.toLocaleString('zh-CN')} 字符</span>
                    <time dateTime={novel.updated_at}>更新于 {dateFormat.format(new Date(novel.updated_at))}</time>
                  </span>
                </span>
                <span className="read-action"><span>查看原文</span><Icon name="next" size={16} /></span>
              </button>
              <button className="openstudio" onClick={()=>setWork(novel)}>进入创作工作台</button>
            </li>
          ))}
        </ul>
      )}
      {file && <TxtImportDialog projectId={projectId} initialFile={file} onClose={() => setFile(null)}
        onSaved={() => { setFile(null); onSaved() }} />}
      {adding && <AddNovelDialog projectId={projectId} onClose={() => setAdding(false)}
        onSaved={() => { setAdding(false); onSaved() }} />}
      {work && <Studio novel={work} close={()=>setWork(undefined)}/>}
      {reading && <ReadNovelDialog projectId={projectId} novelId={reading} onClose={changed => { setReading(null); if (changed) onSaved() }} />}
    </section>
  )
}
