import type { Answer, Meta, StreamEvent } from './types'

async function failure(res: Response): Promise<Error> {
  let detail = `${res.status} ${res.statusText}`
  try {
    const body = await res.json()
    if (typeof body.detail === 'string') detail = body.detail
  } catch {
    /* not JSON */
  }
  return new Error(detail)
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, { headers: { 'Content-Type': 'application/json' }, ...init })
  if (!res.ok) throw await failure(res)
  return res.json() as Promise<T>
}

/** Our own controller that aborts on a timeout or when the caller's signal aborts; `done()` removes both. */
function linked(signal: AbortSignal | undefined, ms: number) {
  const ctl = new AbortController()
  const timer = window.setTimeout(() => ctl.abort(new DOMException('timeout', 'TimeoutError')), ms)
  const onAbort = () => ctl.abort(signal?.reason)
  if (signal?.aborted) onAbort()
  else signal?.addEventListener('abort', onAbort, { once: true })
  return {
    ctl,
    done() {
      window.clearTimeout(timer)
      signal?.removeEventListener('abort', onAbort)
    },
  }
}

export const getMeta = () => call<Meta>('/api/meta')

/** Gives up after `ms` (the server answers with source passages if the model is slow, so this is a last guard). */
export async function ask(question: string, signal?: AbortSignal, ms = 5 * 60_000): Promise<Answer> {
  const { ctl, done } = linked(signal, ms)
  try {
    return await call<Answer>('/api/ask', { method: 'POST', body: JSON.stringify({ question }), signal: ctl.signal })
  } catch (e) {
    if ((e as Error).name === 'TimeoutError' || ctl.signal.reason?.name === 'TimeoutError')
      throw new Error('The server took too long to answer. Please try again.')
    throw e
  } finally {
    done()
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
  const { ctl, done: unlink } = linked(signal, ms)
  let reader: ReadableStreamDefaultReader<string> | null = null
  let final: Answer | null = null
  const handle = (raw: string) => {
    const line = raw.trim()
    if (!line) return
    let ev: StreamEvent
    try {
      ev = JSON.parse(line) as StreamEvent
    } catch {
      console.warn('[pramana] skipped a malformed stream line', line.slice(0, 120))
      return
    }
    if (ev?.type === 'done') final = ev.data
    else if (ev && !final) onEvent(ev)
  }
  try {
    const res = await fetch('/api/ask/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
      signal: ctl.signal,
    })
    if (res.status === 404 || res.status === 405 || !res.body) {
      res.body?.cancel().catch(() => {})
      throw new NotStreamed()
    }
    if (!res.ok) throw await failure(res)
    reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
    let buf = ''
    for (;;) {
      const { value, done } = await reader.read()
      if (value) buf += value
      let nl: number
      while ((nl = buf.indexOf('\n')) >= 0) {
        handle(buf.slice(0, nl))
        buf = buf.slice(nl + 1)
      }
      if (done) {
        handle(buf) // the last line may have no newline
        break
      }
    }
    if (!final) throw new Error('The answer stopped before it was finished. Please try again.')
    return final
  } catch (e) {
    if ((e as Error).name === 'TimeoutError' || ctl.signal.reason?.name === 'TimeoutError')
      throw new Error('The server took too long to answer. Please try again.')
    throw e
  } finally {
    unlink()
    reader?.cancel().catch(() => {})
  }
}
