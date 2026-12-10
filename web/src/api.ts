import type { Answer, Meta } from './types'

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...init })
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') detail = body.detail
    } catch {
      /* not JSON */
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

export const getMeta = () => call<Meta>('/api/meta')

/** Gives up after `ms` (the server answers with source passages if the model is slow, so this is a last guard). */
export async function ask(question: string, signal?: AbortSignal, ms = 5 * 60_000): Promise<Answer> {
  const ctl = new AbortController()
  const timer = window.setTimeout(() => ctl.abort(new DOMException('timeout', 'TimeoutError')), ms)
  signal?.addEventListener('abort', () => ctl.abort(signal.reason))
  try {
    return await call<Answer>('/api/ask', { method: 'POST', body: JSON.stringify({ question }), signal: ctl.signal })
  } catch (e) {
    if ((e as Error).name === 'TimeoutError' || ctl.signal.reason?.name === 'TimeoutError')
      throw new Error('The server took too long to answer. Please try again.')
    throw e
  } finally {
    window.clearTimeout(timer)
  }
}

/** The free host sleeps when idle and takes about a minute to wake: retry the first call a few times. */
export async function getMetaWithRetry(tries = 6, waitMs = 10_000): Promise<Meta> {
  for (let i = 0; ; i++) {
    try {
      return await getMeta()
    } catch (e) {
      if (i >= tries - 1) throw e
      await new Promise((r) => window.setTimeout(r, waitMs))
    }
  }
}
