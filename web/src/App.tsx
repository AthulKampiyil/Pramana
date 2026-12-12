import { useCallback, useEffect, useRef, useState } from 'react'
import { NotStreamed, ask, askStream, getMetaWithRetry } from './api'
import { AnswerView } from './components/AnswerView'
import { StatusBadge } from './components/Badge'
import { STATUS, STEPS, factsLabel } from './labels'
import type { Answer, Meta } from './types'

const FALLBACK_DISCLAIMER = 'For study and reference. Consult a qualified Vaidya before any use.'
const REPO = 'https://github.com/AthulKampiyil/Pramana'

type Theme = 'light' | 'dark'

function readTheme(): Theme | null {
  try {
    const t = localStorage.getItem('pramana-theme')
    return t === 'light' || t === 'dark' ? t : null
  } catch {
    return null
  }
}

function urlQuestion(): string {
  return new URLSearchParams(window.location.search).get('q') ?? ''
}

export default function App() {
  const [meta, setMeta] = useState<Meta | null>(null)
  const [metaError, setMetaError] = useState('')
  const [input, setInput] = useState(urlQuestion)
  const [answer, setAnswer] = useState<Answer | null>(null)
  const [loading, setLoading] = useState('')
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)
  const [theme, setTheme] = useState<Theme | null>(readTheme)
  const abort = useRef<AbortController | null>(null)
  const asked = useRef('') // the question of the last run, for "Try again" even if the box was edited since
  const resultRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    getMetaWithRetry().then(setMeta, (e: Error) => setMetaError(e.message))
  }, [])

  useEffect(() => {
    if (theme) document.documentElement.dataset.theme = theme
    else delete document.documentElement.dataset.theme
  }, [theme])

  const run = useCallback(async (q: string, push = true) => {
    const question = q.trim()
    if (!question) return
    abort.current?.abort()
    const ctl = new AbortController()
    abort.current = ctl
    asked.current = question
    // events and results of an older run (new question, Home, back/forward) must never reach the screen
    const current = () => abort.current === ctl && !ctl.signal.aborted
    setInput(question)
    setError('')
    setAnswer(null)
    setLoading(question)
    if (push && urlQuestion() !== question) {
      window.history.pushState({}, '', `?q=${encodeURIComponent(question)}`)
    }
    requestAnimationFrame(() => resultRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
    try {
      let final: Answer
      try {
        // live answers stream in: the evidence first, then each sentence as AyurParam writes and the verifier checks it
        final = await askStream(
          question,
          (ev) => {
            if (!current()) return
            if (ev.type === 'start')
              setAnswer({ ...ev.data, verified: ev.data.verified ?? [], unverified: ev.data.unverified ?? [], streaming: true })
            else if (ev.type === 'progress') setAnswer((a) => (a ? { ...a, progress: ev.data } : a))
            else if (ev.type === 'sentence')
              setAnswer((a) =>
                a
                  ? ev.data.verified
                    ? { ...a, verified: [...a.verified, ev.data] }
                    : { ...a, unverified: [...a.unverified, ev.data] }
                  : a,
              )
          },
          ctl.signal,
        )
      } catch (e) {
        if (!(e instanceof NotStreamed)) throw e
        final = await ask(question, ctl.signal)
      }
      if (current()) setAnswer(final)
    } catch (e) {
      if (current() && (e as Error).name !== 'AbortError') {
        setAnswer(null) // a half-streamed answer must not stay behind the error, marked as still writing
        setError((e as Error).message || 'Something went wrong.')
      }
    } finally {
      if (abort.current === ctl) setLoading('')
    }
  }, [])

  // open ?q=… on first load, and follow the browser's back / forward buttons
  useEffect(() => {
    const q = urlQuestion()
    if (q) run(q, false)
    const onPop = () => {
      const q2 = urlQuestion()
      if (q2) run(q2, false)
      else {
        abort.current?.abort()
        abort.current = null
        setAnswer(null)
        setInput('')
        setError('')
        setLoading('')
      }
    }
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [run])

  const toggleTheme = () => {
    const dark = theme ? theme === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches
    const next: Theme = dark ? 'light' : 'dark'
    setTheme(next)
    try {
      localStorage.setItem('pramana-theme', next)
    } catch {
      /* private mode */
    }
  }

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1600)
    } catch {
      /* clipboard blocked */
    }
  }

  const goHome = () => {
    abort.current?.abort()
    abort.current = null
    setAnswer(null)
    setInput('')
    setError('')
    setLoading('')
    if (window.location.search) window.history.pushState({}, '', window.location.pathname)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const disclaimer = meta?.disclaimer ?? FALLBACK_DISCLAIMER
  const showResult = loading || error || answer

  return (
    <>
      <nav className="topbar">
        <button className="brand" onClick={goHome} aria-label="Pramāṇa home">
          <img src="/favicon.svg" alt="" width={26} height={26} />
          <span>Pramāṇa</span>
        </button>
        <div className="topbar-actions">
          {answer && !loading && !answer.streaming && (
            <button className="ghost" onClick={copyLink}>
              {copied ? 'Link copied' : 'Copy link'}
            </button>
          )}
          <a className="ghost" href={REPO} target="_blank" rel="noreferrer">
            GitHub
          </a>
          <button className="ghost icon" onClick={toggleTheme} aria-label="Toggle dark mode" title="Toggle dark mode">
            <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden>
              <path
                d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinejoin="round"
              />
            </svg>
          </button>
        </div>
      </nav>

      <main className="wrap">
        <header className="hero">
          <p className="mark" lang="sa">
            प्रमाण
          </p>
          <h1>Pramāṇa</h1>
          <p className="lede">
            Ask the classical texts about <b>Guḍūcī (Giloy) as a Medhya Rasāyana</b>. AyurParam writes every answer
            only from the verses it finds, cites a source for each sentence, and a verifier checks it.
            {meta && meta.live_answers === false && (
              <>
                {' '}
                On this server the demo questions have full answers; for other questions it shows the source
                passages it finds.
              </>
            )}
          </p>
          <ol className="steps">
            {STEPS.map((s, i) => (
              <li key={s.title} className="step" style={{ animationDelay: `${i * 70}ms` }}>
                <i>{i + 1}</i>
                <b>{s.title}</b>
                <span>{s.detail}</span>
              </li>
            ))}
          </ol>
        </header>

        <form
          className="askbox"
          onSubmit={(e) => {
            e.preventDefault()
            run(input)
          }}
        >
          <label htmlFor="q" className="sr-only">
            Your question
          </label>
          <input
            id="q"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask in English or Hindi, e.g. Which form of Guḍūcī is used for memory?"
            maxLength={500}
            autoComplete="off"
          />
          <button type="submit" className="primary" disabled={!input.trim() || !!loading}>
            {loading ? 'Asking…' : 'Ask the texts'}
          </button>
          <p className="hint">
            Sanskrit terms in IAST or Devanagari. Demo questions open instantly
            {meta?.live_answers === false
              ? '; other questions show the source passages only (no AI answer on this server).'
              : meta?.slow_live
                ? '; other questions run AyurParam live and can take a minute or more.'
                : '.'}
          </p>
        </form>

        <section className="demos" aria-label="Demo questions">
          <h2 className="label">Try a demo question</h2>
          <div className="demo-grid">
            {(meta?.demo_questions ?? []).map((d) => (
              <button
                key={d.id}
                className={`demo${answer?.question === d.question ? ' on' : ''}`}
                onClick={() => run(d.question)}
                lang={/[ऀ-ॿ]/.test(d.question) ? 'hi' : undefined}
              >
                {d.question}
              </button>
            ))}
            {!meta && !metaError && [0, 1, 2, 3].map((i) => <div key={i} className="demo skel" />)}
          </div>
          {metaError && <p className="error-inline">Could not reach the Pramāṇa server ({metaError}).</p>}
        </section>

        <div ref={resultRef} className="result-anchor" />
        {showResult && (
          <div className="result-wrap">
            {loading && !answer ? (
              <Loading question={loading} />
            ) : error ? (
              <div className="alert danger" role="alert">
                <span className="alert-ico" aria-hidden>
                  !
                </span>
                <div>
                  <h3>The answer could not be made</h3>
                  <p>{error}</p>
                  <button className="ghost" onClick={() => run(asked.current || input, false)}>
                    Try again
                  </button>
                </div>
              </div>
            ) : (
              answer && <AnswerView key={answer.question} a={answer} disclaimer={disclaimer} />
            )}
          </div>
        )}
      </main>

      <footer className="foot">
        {!answer && <p className="foot-disc">{disclaimer}</p>}
        <details className="legend">
          <summary>Review badges: how far each source has been checked</summary>
          <div className="legend-chips">
            {Object.keys(STATUS).map((k) => (
              <StatusBadge key={k} status={k} />
            ))}
          </div>
        </details>
        <p>
          <b>Credits</b>
          <br />
          {(meta?.credits ?? []).join(' · ')}
        </p>
        <p>
          Texts are downloaded at run time and not redistributed · Code under the MIT licence
          {meta && (
            <>
              <br />
              Model backend: {meta.backend}
              {meta.facts && ` · ${factsLabel(meta.facts)}${meta.facts_reason ? ` (${meta.facts_reason})` : ''}`}
              {meta.cache?.built_at && ` · demo answers built ${meta.cache.built_at} (${meta.cache.status ?? ''})`}
            </>
          )}
        </p>
      </footer>
    </>
  )
}

function Loading({ question }: { question: string }) {
  return (
    <section className="result loading" aria-busy="true">
      <header className="qhead">
        <h2 lang={/[\u0900-\u097F]/.test(question) ? 'hi' : undefined}>{question}</h2>
      </header>
      <div className="loading-row">
        <span className="spinner" aria-hidden />
        <span>Searching the texts and writing the answer…</span>
      </div>
      <div className="skel-stats">
        {[0, 1, 2, 3].map((i) => (
          <div key={i} className="skel" />
        ))}
      </div>
      <div className="skel skel-block" />
      <div className="skel skel-block short" />
    </section>
  )
}
