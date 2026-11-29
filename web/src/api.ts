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

export const ask = (question: string, signal?: AbortSignal) =>
  call<Answer>('/api/ask', { method: 'POST', body: JSON.stringify({ question }), signal })
