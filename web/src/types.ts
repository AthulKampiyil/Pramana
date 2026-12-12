// Mirrors pramana/schema.py (Answer.to_dict) and pramana/api.py responses.

export interface Evidence {
  eid: string
  kind: 'fact' | 'verse' | string
  source_id: string
  source_name: string
  ref: string
  text_iast: string
  text_dev: string
  translation: string
  facts: string[]
  terms: Record<string, string>
  status: string
  claim_ids: string[]
  note: string
  score: number
}

export interface Sentence {
  text: string
  citations: string[]
  verified: boolean
  reason: string
  dose_label: boolean
  cited_by?: string
  text_en?: string
  translation_note?: string
  /** plain-language reason it passed or failed; evidence words that matched; its own words the source lacks */
  why?: string
  matched?: string[]
  missing?: string[]
  /** verified | partial (unverified, but part of it is in the cited source) | unsupported; overlap = that share */
  support?: 'verified' | 'partial' | 'unsupported' | string
  overlap?: number
}

export interface Warning {
  kind: 'emergency' | 'population' | 'caution' | 'dose' | 'gap' | string
  title: string
  text: string
  source: string
  status: string
  group: string
}

export interface Disagreement {
  property_type: string
  values: Record<string, string[]>
  note: string
}

export interface Answer {
  question: string
  language: string
  herb: string
  emergency: boolean
  warnings: Warning[]
  verified: Sentence[]
  unverified: Sentence[]
  evidence: Evidence[]
  disagreements: Disagreement[]
  not_found: boolean
  raw_answer: string
  plain_answer: string
  disclaimer: string
  backend: string
  facts_backend?: string
  verify_mode: string
  hindi_mode?: string
  timings: Record<string, number>
  from_cache: boolean
  built_with: string
  herb_assumed?: boolean
  model_question?: string
  evidence_only?: boolean
  notice?: string
  /** set by the app while /api/ask/stream is still sending sentences */
  streaming?: boolean
  progress?: { done: number; total: number }
}

export type StreamEvent =
  | { type: 'start'; data: Answer }
  | { type: 'progress'; data: { done: number; total: number } }
  | { type: 'sentence'; data: Sentence }
  | { type: 'done'; data: Answer }

export interface DemoQuestion {
  id: string
  question: string
  plain?: boolean
  cached: boolean
}

export interface Meta {
  backend: string
  verify: string
  facts?: string
  facts_reason?: string
  demo_questions: DemoQuestion[]
  cache: { built_at?: string; status?: string; llm?: { backend?: string; device?: string } }
  disclaimer: string
  credits: string[]
  slow_live: boolean
  live_answers?: boolean
}
