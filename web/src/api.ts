import type { Answer, Meta, StreamEvent } from './types'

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

/**
 * The answer as it is made (NDJSON from /api/ask/stream): the evidence first, then each checked sentence.
 * Resolves with the final answer. Throws NotStreamed when the server has no stream endpoint (older server),
 * so the caller can fall back to ask().
 */
export class NotStreamed extends Error {}

export async function askStream(
  question: string,
  onEvent: (e: StreamEvent) => void,
  signal?: AbortSignal,
  ms = 5 * 60_000,
): Promise<Answer> {
  const ctl = new AbortController()
  const timer = window.setTimeout(() => ctl.abort(new DOMException('timeout', 'TimeoutError')), ms)
  signal?.addEventListener('abort', () => ctl.abort(signal.reason))
  try {
    const res = await fetch('/api/ask/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
      signal: ctl.signal,
    })
    if (res.status === 404 || res.status === 405 || !res.body) throw new NotStreamed()
    if (!res.ok) throw new Error(`${res.status} ${res.statusText}`)
    const reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
    let buf = ''
    let final: Answer | null = null
    for (;;) {
      const { value, done } = await reader.read()
      if (value) buf += value
      let nl: number
      while ((nl = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, nl).trim()
        buf = buf.slice(nl + 1)
        if (!line) continue
        const ev = JSON.parse(line) as StreamEvent
        if (ev.type === 'done') final = ev.data
        else onEvent(ev)
      }
      if (done) break
    }
    if (!final) throw new Error('The answer stopped before it was finished. Please try again.')
    return final
  } catch (e) {
    if ((e as Error).name === 'TimeoutError' || ctl.signal.reason?.name === 'TimeoutError')
      throw new Error('The server took too long to answer. Please try again.')
    throw e
  } finally {
    window.clearTimeout(timer)
  }
}
