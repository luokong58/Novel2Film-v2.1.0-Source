export async function request(url: string, options: RequestInit, timeoutMessage?: string): Promise<unknown> {
  const timeout = AbortSignal.timeout(8000)
  const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout
  let response: Response | undefined
  let body: unknown
  try {
    response = await fetch(url, { ...options, cache: 'no-store', signal })
    body = response.status === 204 ? null : await response.json()
  } catch (error) {
    if (timeout.aborted) {
      if (timeoutMessage) throw new Error(timeoutMessage)
      const method = options.method ?? 'GET'
      throw new Error(method === 'POST'
        ? '请求超时，请先刷新列表确认内容是否已经保存。'
        : method === 'PATCH'
          ? '保存超时，请重新加载项目详情确认修改是否生效。'
          : method === 'DELETE'
            ? '删除请求超时，请返回项目首页确认项目是否仍然存在。'
            : '加载超时，请稍后重试。')
    }
    if (error instanceof SyntaxError && response?.ok) throw new Error('服务返回的数据异常，请确认后端版本。')
    if (options.body instanceof File) {
      throw new Error('无法读取文件或连接本机服务。请检查后端和原文件，重新选择前先核对列表。')
    }
    throw new Error('无法连接项目服务，请确认后端已启动。')
  }
  if (!response.ok) {
    const message = (body as { error?: { message?: unknown } } | null)?.error?.message
    throw new Error(typeof message === 'string' ? message : '请求失败，请稍后重试。')
  }
  return body
}
