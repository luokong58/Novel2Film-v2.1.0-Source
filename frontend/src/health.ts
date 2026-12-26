export const healthPath = '/api/health'

export type HealthState = 'checking' | 'online' | 'offline' | 'database' | 'invalid' | 'timeout'

export async function checkHealth(signal: AbortSignal): Promise<HealthState> {
  try {
    const response = await fetch(healthPath, { signal, cache: 'no-store' })
    // Vite can return a proxy error when the API process has stopped.
    if (!response.ok && response.status !== 503) return 'offline'
    const body = await response.json()
    if (body?.service !== 'novel2film') return 'invalid'
    if (response.status === 200 && body.status === 'ok' && body.database === 'ok') {
      return 'online'
    }
    if (response.status === 503 && body.status === 'error' && body.database === 'unavailable') {
      return 'database'
    }
    return 'invalid'
  } catch (error) {
    if (signal.aborted) return 'timeout'
    return error instanceof SyntaxError ? 'invalid' : 'offline'
  }
}
