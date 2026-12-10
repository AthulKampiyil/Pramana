import { useMemo, useRef, useState } from 'react'
import { factsLabel, weakest } from '../labels'
import type { Answer, Evidence, Sentence } from '../types'
import { Chip, StatusBadge } from './Badge'
import { EvidenceCard } from './EvidenceCard'

type Tab = 'answer' | 'evidence' | 'disagree' | 'plain'

export function AnswerView({ a, disclaimer }: { a: Answer; disclaimer: string }) {
  const [tab, setTab] = useState<Tab>(a.evidence_only && a.evidence.length ? 'evidence' : 'answer')
  const [flash, setFlash] = useState<string>('')
  const cards = useRef<Record<string, HTMLElement | null>>({})
  const ev = useMemo(() => Object.fromEntries(a.evidence.map((e) => [e.eid, e])), [a.evidence])
  const lang = a.language === 'hi' ? 'hi' : undefined

  // citation click -> open the evidence tab and bring that card into view
  const openCitation = (eid: string) => {
    setTab('evidence')
    setFlash(eid)
    requestAnimationFrame(() =>
      requestAnimationFrame(() => cards.current[eid]?.scrollIntoView({ behavior: 'smooth', block: 'center' })),
    )
    window.setTimeout(() => setFlash(''), 1800)
  }

  const src = a.from_cache
    ? `Precomputed · ${a.built_with || a.backend}`
    : a.evidence_only
      ? 'Sources only · no AI answer'
      : `Live · ${a.backend}`
  const review = weakest(a.evidence.map((e) => e.status))

  return (
    <section className="result" aria-live="polite">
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
              <p key={i}>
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
          <Warnings a={a} />
          {!a.evidence_only && <Stats a={a} />}

          <div className="tabs" role="tablist">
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

          <div className="panel" role="tabpanel">
            {tab === 'answer' && <AnswerPanel a={a} ev={ev} onCite={openCitation} />}
            {tab === 'evidence' &&
              (a.evidence.length ? (
                a.evidence.map((e) => (
                  <EvidenceCard
                    key={e.eid}
                    e={e}
                    highlighted={flash === e.eid}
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
    <button role="tab" aria-selected={on} className={`tab${on ? ' on' : ''}`} onClick={() => props.setTab(props.id)}>
      {props.children}
    </button>
  )
}

function Warnings({ a }: { a: Answer }) {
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
                <li key={i}>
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
          <div>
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
          {secs.toFixed(1)}
          <small>s</small>
        </div>
        <div className="t">{a.from_cache ? 'precomputed' : 'answer time'}</div>
      </div>
    </div>
  )
}

function Cites({ s, ev, onCite }: { s: Sentence; ev: Record<string, Evidence>; onCite: (eid: string) => void }) {
  return (
    <>
      {s.citations.map((c) => {
        const e = ev[c]
        return (
          <button
            key={c}
            className={s.cited_by === 'verifier' ? 'cite matched' : 'cite'}
            title={
              e
                ? `${e.source_name} · ${e.ref}` +
                  (s.cited_by === 'verifier' ? ' · source matched by the verifier, not cited by the model' : '')
                : 'citation not in the evidence list'
            }
            onClick={() => e && onCite(c)}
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

function AnswerPanel(props: { a: Answer; ev: Record<string, Evidence>; onCite: (eid: string) => void }) {
  const { a, ev, onCite } = props
  const lang = a.language === 'hi' ? 'hi' : undefined
  return (
    <>
      {a.verified.length ? (
        <div className="answer" lang={lang}>
          <div className="answer-hd">✓ Verified against the sources</div>
          {a.verified.map((s, i) => (
            <p key={i} className="sent">
              {s.text}
              <Cites s={s} ev={ev} onCite={onCite} />
              {s.dose_label && <span className="dose">Classical reference, not a prescription.</span>}
              <English s={s} />
            </p>
          ))}
          {a.hindi_mode === 'translate' && (
            <p className="matched-note" lang="en">
              Checked in English, then translated to Hindi by AyurParam. The English that was checked is shown
              under each sentence; the Hindi translation itself is not checked against the sources.
            </p>
          )}
          {a.verified.some((s) => s.cited_by === 'verifier') && (
            <p className="matched-note">
              * AyurParam gave no evidence number here; the verifier matched the sentence to the source shown.
            </p>
          )}
        </div>
      ) : (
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
            <span>Unverified: the verifier could not match these to the evidence</span>
            <span className="count">{a.unverified.length}</span>
          </summary>
          {a.unverified.map((s, i) => (
            <p key={i} className="sent">
              {s.text}
              <Cites s={s} ev={ev} onCite={onCite} />
              <English s={s} />
              <span className="why">{s.reason}</span>
            </p>
          ))}
        </details>
      )}
    </>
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
