import { useState, useRef } from 'react'
import { request } from '../api/http'
type Preview = {
  token: string
  content: string
  characters: number
  chapters: number
}
export function Documents({
  project,
  done,
}: {
  project: string
  done: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [file, setFile] = useState<File>(),
    [data, setData] = useState<Preview>(),
    [title, setTitle] = useState(''),
    [busy, setBusy] = useState(false),
    [error, setError] = useState('')
  async function send(f: File, token = '') {
    setBusy(true)
    setError('')
    try {
      const result = await request(
        '/api/projects/' +
          project +
          '/documents/' +
          (token ? 'confirm' : 'preview'),
        {
          body: f,
          method: 'POST',
          headers: {
            'X-Project-ID': project,
            'X-File-Name': encodeURIComponent(f.name),
            'X-Title': encodeURIComponent(title),
            'X-Preview-Token': token,
          },
        },
      )
      if (token) {
        dialog.current?.close()
        done()
      } else setData(result as Preview)
    } catch (e) {
      setError(String(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <>
      <label className="secondary cursor-pointer">
        导入 DOCX / PDF
        <input
          hidden
          type="file"
          accept=".docx,.pdf"
          onChange={(e) => {
            const f = e.target.files?.[0]
            e.target.value = ''
            if (!f) return
            setFile(f)
            setTitle(f.name.replace(/\.[^.]+$/, ''))
            setData(undefined)
            dialog.current?.showModal()
            void send(f)
          }}
        />
      </label>
      <dialog
        ref={dialog}
        className="m-auto rounded-xl bg-zinc-900 text-white p-6 w-xl max-w-[94vw] backdrop:bg-black/70"
        onCancel={(e) => {
          if (busy) e.preventDefault()
        }}
      >
        <h2>核对文档 · {file?.name}</h2>
        {data && (
          <>
            <input
              className="p-2 border my-3 w-full"
              aria-label="文档名称"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
            <p>
              {data.characters} 字符 · {data.chapters} 章 ·
              仅保留提取的文字，请核对阅读顺序
            </p>
            <pre className="whitespace-pre-wrap break-all max-h-[45vh] overflow-auto my-4">
              {data.content}
            </pre>
          </>
        )}
        {error && <p role="alert">{error}</p>}
        <div className="flex justify-end gap-3 mt-4">
          <button disabled={busy} onClick={() => dialog.current?.close()}>
            取消
          </button>
          <button
            className="primary"
            disabled={busy || !data || !title.trim()}
            onClick={() => file && data && send(file, data.token)}
          >
            {busy ? '处理中…' : '确认保存文档'}
          </button>
        </div>
      </dialog>
    </>
  )
}
