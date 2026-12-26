import { useEffect, useState } from 'react'

type Resource<T> =
  | { status: 'loading' }
  | { status: 'ready', data: T }
  | { status: 'error', message: string }

export function useResource<T>(load: (signal: AbortSignal) => Promise<T>) {
  const [resource, setResource] = useState<Resource<T>>({ status: 'loading' })
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    setResource({ status: 'loading' })
    load(signal).then(
      (data) => {
        if (!signal.aborted) setResource({ status: 'ready', data })
      },
      (error: unknown) => {
        if (!signal.aborted) setResource({
          status: 'error',
          message: error instanceof Error ? error.message : '加载失败，请稍后重试。',
        })
      },
    )
    return () => controller.abort()
  }, [load, revision])

  return { resource, reload: () => setRevision((value) => value + 1) }
}
