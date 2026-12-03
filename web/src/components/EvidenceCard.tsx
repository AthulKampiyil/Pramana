import { forwardRef } from 'react'
import type { Evidence } from '../types'
import { StatusBadge } from './Badge'

interface Props {
  e: Evidence
  highlighted: boolean
}

export const EvidenceCard = forwardRef<HTMLElement, Props>(function EvidenceCard({ e, highlighted }, ref) {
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
              {e.text_dev}
            </p>
          )}
          {e.text_iast && <p className="iast">{e.text_iast}</p>}
        </div>
      )}

      {e.translation && (
        <section className="ev-sec">
          <h4>Meaning</h4>
          <p>{e.translation}</p>
        </section>
      )}

      {facts.length > 0 && (
        <section className="ev-sec">
          <h4>Facts recorded</h4>
          <div className="facts">
            {facts.map((f, i) => (
              <span key={i} className="fact">
                {f}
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

      {e.note && <p className="ev-note">Note: {e.note}</p>}
    </article>
  )
})
