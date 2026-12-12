import { useEffect, useMemo, useRef, useState } from 'react'
import { factsLabel, weakest } from '../labels'
import type { Answer, Evidence, Sentence } from '../types'
import { Chip, StatusBadge } from './Badge'
import { EvidenceCard } from './EvidenceCard'
import { Highlight } from './Highlight'

type Tab = 'answer' | 'evidence' | 'disagree' | 'plain'

export function AnswerView({ a, disclaimer }: { a: Answer; disclaimer: string }) {
  const [picked, setTab] = useState<Tab>(a.evidence_only && a.evidence.length ? 'evidence' : 'answer')
  const [flash, setFlash] = useState<string>('')
  const flashTimer = useRef(0)
  useEffect(() => () => window.clearTimeout(flashTimer.current), [])
  // the sentence the reader clicked: its source passage shows the matching words highlighted
  const [focus, setFocus] = useState<{ eid: string; words: string[] } | null>(null)
  const cards = useRef<Record<string, HTMLElement | null>>({})
  const ev = useMemo(() => Object.fromEntries(a.evidence.map((e) => [e.eid, e])), [a.evidence])
  const lang = a.language === 'hi' ? 'hi' : undefined
  // the tabs this answer has; a streamed answer can end as sources-only (model failed), so fall back if needed
  const tabs: Tab[] = [
    ...(!a.evidence_only || a.not_found ? (['answer'] as const) : []),
    'evidence',
    'disagree',
    ...(a.plain_answer ? (['plain'] as const) : []),
  ]
  const tab: Tab = tabs.includes(picked) ? picked : 'evidence'
  const onTabKey = (e: React.KeyboardEvent) => {
    const step = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0
    if (!step) return
    e.preventDefault()
    const next = tabs[(tabs.indexOf(tab) + step + tabs.length) % tabs.length]
    setTab(next)
    document.getElementById(`tab-${next}`)?.focus()
  }

  // citation click -> open the evidence tab and bring that card into view
  const openCitation = (eid: string, words: string[] = []) => {
    setTab('evidence')
    setFlash(eid)
    setFocus({ eid, words })
    requestAnimationFrame(() =>
      requestAnimationFrame(() => cards.current[eid]?.scrollIntoView({ behavior: 'smooth', block: 'center' })),
    )
    window.clearTimeout(flashTimer.current)
    flashTimer.current = window.setTimeout(() => setFlash(''), 1800)
  }

  const src = a.streaming
    ? `Live · ${a.backend} · writing…`
    : a.from_cache
    ? `Precomputed · ${a.built_with || a.backend}`
    : a.evidence_only
      ? 'Sources only · no AI answer'
      : `Live · ${a.backend}`
  const review = weakest(a.evidence.map((e) => e.status))

  return (
    <section className="result" aria-live="polite" aria-busy={!!a.streaming}>
      <header className="qhead">
        <h2 lang={lang}>{a.question}</h2>
        <div className="meta">
          <Chip>{src}</Chip>
          {!a.evidence_only && <Chip>Verifier: {a.verify_mode}</Chip>}
          {a.herb_assumed && !a.not_found && <Chip>No herb named: shown for Guḍūcī</Chip>}
          {a.facts_backend && <Chip>{factsLabel(a.facts_backend)}</Chip>}
          {a.evidence.length > 0 && review && <StatusBadge status={review} />}
        </div>
      </header>

      {a.emergency ? (
        <div className="alert danger" role="alert">
          <span className="alert-ico" aria-hidden>
            !
          </span>
          <div>
            <h3>This needs urgent medical care</h3>
            {a.warnings.map((w, i) => (
              <p key={i} lang={lang}>
                <b>{w.title}.</b> {w.text}
              </p>
            ))}
          </div>
        </div>
      ) : (
        <>
          {a.model_question && (
            <p className="matched-note">
              AyurParam was asked: <i>{a.model_question}</i>
              {a.warnings.some((w) => w.kind === 'population')
                ? ' The texts cannot answer for a person; the safety warnings answer that part.'
                : ''}
            </p>
          )}
          {a.evidence_only && a.notice && (
            <div className="alert info" role="status">
              <span className="alert-ico" aria-hidden>
                i
              </span>
              <div>
                <h3>Source passages only</h3>
                <p>{a.notice}</p>
              </div>
            </div>
          )}
          {!a.evidence_only && a.notice && !a.streaming && (
            <div className="alert info" role="status">
              <span className="alert-ico" aria-hidden>
                i
              </span>
              <div>
                <p>{a.notice}</p>
              </div>
            </div>
          )}
          <Warnings a={a} lang={lang} />
          {!a.evidence_only && <Stats a={a} />}

          <div className="tabs" role="tablist" aria-label="Answer views" onKeyDown={onTabKey}>
            {(!a.evidence_only || a.not_found) && (
              <TabButton id="answer" tab={tab} setTab={setTab}>
                Answer
              </TabButton>
            )}
            <TabButton id="evidence" tab={tab} setTab={setTab}>
              Evidence <span className="count">{a.evidence.length}</span>
            </TabButton>
            <TabButton id="disagree" tab={tab} setTab={setTab}>
              Where texts disagree <span className="count">{a.disagreements.length}</span>
            </TabButton>
            {a.plain_answer && (
              <TabButton id="plain" tab={tab} setTab={setTab}>
                Compare: plain AyurParam
              </TabButton>
            )}
          </div>

          <div className="panel" role="tabpanel" id="tabpanel" aria-labelledby={`tab-${tab}`}>
            {tab === 'answer' && <AnswerPanel a={a} ev={ev} onCite={openCitation} />}
            {tab === 'evidence' &&
              (a.evidence.length ? (
                a.evidence.map((e) => (
                  <EvidenceCard
                    key={e.eid}
                    e={e}
                    highlighted={flash === e.eid}
                    marks={focus?.eid === e.eid ? focus.words : undefined}
                    ref={(el) => {
                      cards.current[e.eid] = el
                    }}
                  />
                ))
              ) : (
                <p className="empty">No passage in the texts matched this question.</p>
              ))}
            {tab === 'disagree' && <DisagreePanel a={a} />}
            {tab === 'plain' && (
              <>
                <p className="empty plainnote">
                  The same model without retrieval or checking, for comparison. No citations, not verified.
                </p>
                <div className="plain">{a.plain_answer}</div>
              </>
            )}
          </div>
        </>
      )}

      <p className="disc">{a.disclaimer || disclaimer}</p>
    </section>
  )
}

function TabButton(props: { id: Tab; tab: Tab; setTab: (t: Tab) => void; children: React.ReactNode }) {
  const on = props.tab === props.id
  return (
    <button
      role="tab"
      id={`tab-${props.id}`}
      aria-selected={on}
      aria-controls="tabpanel"
      tabIndex={on ? 0 : -1}
      className={`tab${on ? ' on' : ''}`}
      onClick={() => props.setTab(props.id)}
    >
      {props.children}
    </button>
  )
}

/** `lang`: safety warnings (emergency, population, dose, gap) come in Hindi for Hindi questions; cautions do not. */
function Warnings({ a, lang }: { a: Answer; lang?: string }) {
  const pop = a.warnings.filter((w) => w.kind === 'population' || w.kind === 'dose')
  const gaps = a.warnings.filter((w) => w.kind === 'gap')
  const cau = a.warnings.filter((w) => w.kind === 'caution')
  const [open, setOpen] = useState(pop.length > 0)
  return (
    <>
      {pop.length > 0 && (
        <div className="alert warn" role="alert">
          <span className="alert-ico" aria-hidden>
            !
          </span>
          <div>
            <h3>Please read before the answer</h3>
            <ul>
              {pop.map((w, i) => (
                <li key={i} lang={lang}>
                  <b>{w.title}.</b> {w.text}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
      {gaps.map((w, i) => (
        <div key={i} className="alert info">
          <span className="alert-ico" aria-hidden>
            i
          </span>
          <div lang={lang}>
            <h3>{w.title}</h3>
            <p>{w.text}</p>
          </div>
        </div>
      ))}
      {cau.length > 0 && (
        <details className="cautions" open={open} onToggle={(e) => setOpen((e.target as HTMLDetailsElement).open)}>
          <summary>
            <span>Cautions recorded for this herb</span>
            <span className="count">{cau.length}</span>
          </summary>
          <div className="caution-list">
            {cau.map((w, i) => (
              <div key={i} className="caution">
                <div className="caution-hd">
                  <b>{w.title}</b>
                  <StatusBadge status={w.status} />
                </div>
                <p>{w.text}</p>
                <p className="src">Source: {w.source || 'to be added'}</p>
              </div>
            ))}
          </div>
        </details>
      )}
    </>
  )
}

function Stats({ a }: { a: Answer }) {
  const total = a.verified.length + a.unverified.length
  const pct = total ? Math.round((100 * a.verified.length) / total) : 0
  const sources = new Set(a.evidence.map((e) => e.source_id)).size
  const secs = a.timings?.total ?? 0
  return (
    <div className="stats">
      <div className="stat">
        <div className="n">
          {a.verified.length}
          <small>/{total}</small>
        </div>
        <div className="t">sentences verified</div>
        <div className="bar">
          <span style={{ width: `${pct}%` }} />
        </div>
        {partial(a).length > 0 && <div className="t sub">+ {partial(a).length} partly supported</div>}
      </div>
      <div className="stat">
        <div className="n">{a.evidence.length}</div>
        <div className="t">evidence passages</div>
      </div>
      <div className="stat">
        <div className="n">{sources}</div>
        <div className="t">classical sources</div>
      </div>
      <div className="stat">
        <div className="n">
          {a.streaming ? '…' : secs.toFixed(1)}
          {!a.streaming && <small>s</small>}
        </div>
        <div className="t">{a.streaming ? 'still writing' : a.from_cache ? 'precomputed' : 'answer time'}</div>
      </div>
    </div>
  )
}

type OnCite = (eid: string, words?: string[]) => void

function Cites({ s, ev, onCite }: { s: Sentence; ev: Record<string, Evidence>; onCite: OnCite }) {
  return (
    <>
      {s.citations.map((c, i) => {
        const e = ev[c]
        return (
          <button
            key={`${c}-${i}`}
            className={s.cited_by === 'verifier' ? 'cite matched' : 'cite'}
            title={
              e
                ? `${e.source_name} · ${e.ref}` +
                  (s.cited_by === 'verifier' ? ' · source matched by the verifier, not cited by the model' : '')
                : 'citation not in the evidence list'
            }
            onClick={() => e && onCite(c, s.matched)}
            disabled={!e}
          >
            {c}
            {s.cited_by === 'verifier' && <span aria-hidden>*</span>}
          </button>
        )
      })}
    </>
  )
}

/** Hindi answers: a sentence is Hindi only once translated; while streaming, or when its translation failed, it is
 * English (Devanagari font and a Hindi voice would be wrong for it). */
function sentLang(a: Answer, s: Sentence): string | undefined {
  if (a.language !== 'hi') return undefined
  return /[\u0900-\u097F]/.test(s.text) ? 'hi' : 'en'
}

function AnswerPanel(props: { a: Answer; ev: Record<string, Evidence>; onCite: OnCite }) {
  const { a, ev, onCite } = props
  return (
    <>
      {a.streaming && <Writing a={a} />}
      {a.verified.length ? (
        <div className="answer">
          <div className="answer-hd">✓ Verified against the sources</div>
          {a.verified.map((s, i) => (
            <p key={i} className="sent" lang={sentLang(a, s)}>
              {s.text}
              <Cites s={s} ev={ev} onCite={onCite} />
              {s.dose_label && <span className="dose">Classical reference, not a prescription.</span>}
              <English s={s} />
              {s.why && s.citations.length > 0 && (
                <button className="why ok" lang="en" onClick={() => onCite(s.citations[0], s.matched)}>
                  ✓ {s.why} <u>Show the matching words</u>
                </button>
              )}
            </p>
          ))}
          {a.hindi_mode === 'translate' && (
            <p className="matched-note" lang="en">
              Checked in English, then translated to Hindi by AyurParam. The English that was checked is shown
              under each sentence; the Hindi translation itself is not checked against the sources.
            </p>
          )}
          {a.verified.some((s) => s.cited_by === 'verifier') && (
            <p className="matched-note" lang="en">
              * AyurParam gave no evidence number here; the verifier matched the sentence to the source shown.
            </p>
          )}
        </div>
      ) : a.streaming ? null : (
        <div className="alert info">
          <span className="alert-ico" aria-hidden>
            i
          </span>
          <div>
            <h3>Nothing could be verified</h3>
            <p>No sentence of the answer could be checked against the evidence.</p>
          </div>
        </div>
      )}
      {a.unverified.length > 0 && (
        <details className="unv">
          <summary>
            <span>
              Not verified: the verifier caught these, so they are not part of the answer
              {partial(a).length > 0 && (
                <span className="unv-split">
                  {' '}
                  ({partial(a).length} partly supported, {a.unverified.length - partial(a).length} not supported)
                </span>
              )}
            </span>
            <span className="count">{a.unverified.length}</span>
          </summary>
          <p className="matched-note">
            Words the cited source does not contain are <mark className="miss">marked</mark>. “Partly supported” means
            part of the sentence is in its source: read the source before relying on it.
          </p>
          {[...partial(a), ...a.unverified.filter((s) => s.support !== 'partial')].map((s, i) => (
            <p key={i} className={s.support === 'partial' ? 'sent part' : 'sent'} lang={sentLang(a, s)}>
              {s.support === 'partial' && (
                <span className="tag part" lang="en">
                  ◐ Partly supported{typeof s.overlap === 'number' ? ` · ${Math.round(s.overlap * 100)}%` : ''}
                </span>
              )}
              {s.text_en && s.text_en !== s.text ? s.text : <Highlight text={s.text} words={s.missing} cls="miss" />}
              <Cites s={s} ev={ev} onCite={onCite} />
              <English s={s} />
              {s.support === 'partial' ? (
                <button
                  className="why part"
                  lang="en"
                  onClick={() => s.citations[0] && onCite(s.citations[0], s.matched)}
                >
                  ◐ Not verified, partly supported: {s.why || s.reason} <u>Show what matches</u>
                </button>
              ) : (
                <span className="why no" lang="en">
                  ✗ Not supported: {s.why || s.reason}
                </span>
              )}
            </p>
          ))}
        </details>
      )}
    </>
  )
}

/** Unverified sentences that their cited source partly backs (never counted as verified). */
function partial(a: Answer): Sentence[] {
  return a.unverified.filter((s) => s.support === 'partial')
}

/** Shown while the answer streams in: which passage AyurParam is reading now. */
function Writing({ a }: { a: Answer }) {
  const p = a.progress
  return (
    <div className="loading-row writing" role="status">
      <span className="spinner" aria-hidden />
      <span>
        {p
          ? `AyurParam is reading source passage ${Math.min(p.done + 1, p.total)} of ${p.total}; each sentence is checked as soon as it is written…`
          : 'Preparing the answer…'}
        {a.language === 'hi' && ' Hindi answers are written and checked in English, then translated at the end.'}
      </span>
    </div>
  )
}

/** Hindi answers: the English sentence that was actually verified, or why the translation was not shown. */
function English({ s }: { s: Sentence }) {
  if (s.translation_note) return <span className="why" lang="en">{s.translation_note}</span>
  if (!s.text_en || s.text_en === s.text) return null
  return (
    <span className="en-checked" lang="en">
      Checked in English: {s.text_en}
    </span>
  )
}

function DisagreePanel({ a }: { a: Answer }) {
  if (!a.disagreements.length) return <p className="empty">The evidence found shows no opposite values between texts.</p>
  return (
    <>
      {a.disagreements.map((d, i) => (
        <div key={i} className="dis">
          <div className="dis-pt">{d.property_type}</div>
          <div className="dis-vs">
            {Object.entries(d.values).map(([v, src], j) => (
              <div key={v} className="dis-side-wrap">
                {j > 0 && <span className="dis-or">vs</span>}
                <div className="dis-side">
                  <b>{v}</b>
                  <span>{src.join(', ')}</span>
                </div>
              </div>
            ))}
          </div>
          {d.note && <p className="ev-note">{d.note}</p>}
        </div>
      ))}
    </>
  )
}
