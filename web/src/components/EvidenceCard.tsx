import { forwardRef } from 'react'
import type { Evidence } from '../types'
import { StatusBadge } from './Badge'
import { Highlight } from './Highlight'

interface Props {
  e: Evidence
  highlighted: boolean
  /** words of this passage that matched the sentence the reader clicked (from the verifier) */
  marks?: string[]
}

export const EvidenceCard = forwardRef<HTMLElement, Props>(function EvidenceCard({ e, highlighted, marks }, ref) {
  const facts = e.facts.flatMap((f) => f.split('; ')).filter(Boolean)
  const terms = Object.entries(e.terms ?? {})
  return (
    <article ref={ref} id={`ev-${e.eid}`} className={`ev${highlighted ? ' flash' : ''}`}>
      <header className="ev-top">
        <div className="ev-title">
          <span className="ev-id">{e.eid}</span>
          <span className="ev-src">{e.source_name}</span>
          <span className="ev-ref">{e.ref}</span>
        </div>
        <StatusBadge status={e.status} />
      </header>

      {(e.text_dev || e.text_iast) && (
        <div className="verse">
          {e.text_dev && (
            <p className="dev" lang="sa">
              <Highlight text={e.text_dev} words={marks} />
            </p>
          )}
          {e.text_iast && (
            <p className="iast">
              <Highlight text={e.text_iast} words={marks} />
            </p>
          )}
        </div>
      )}

      {e.translation && (
        <section className="ev-sec">
          <h4>Meaning</h4>
          <p>
            <Highlight text={e.translation} words={marks} />
          </p>
        </section>
      )}

      {facts.length > 0 && (
        <section className="ev-sec">
          <h4>Facts recorded</h4>
          <div className="facts">
            {facts.map((f, i) => (
              <span key={i} className="fact">
                <Highlight text={f} words={marks} />
              </span>
            ))}
          </div>
        </section>
      )}

      {terms.length > 0 && (
        <section className="ev-sec">
          <h4>Terms (NAMASTE / WHO)</h4>
          <dl className="terms">
            {terms.map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}

      {marks && marks.length > 0 && (
        <p className="ev-marks">
          <mark className="hit">Highlighted</mark>: the words the verifier matched to the sentence you clicked.
        </p>
      )}

      {e.note && <p className="ev-note">Note: {e.note}</p>}
    </article>
  )
})
