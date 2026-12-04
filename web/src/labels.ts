// Review status of the claims behind each item (weakest one wins).
export const STATUS: Record<string, { label: string; tone: 'ok' | 'mid' | 'low' | 'plain' }> = {
  accepted: { label: 'Expert-accepted', tone: 'ok' },
  edited: { label: 'Expert-edited', tone: 'ok' },
  self_checked: { label: 'Self-checked', tone: 'mid' },
  draft: { label: 'Draft · not yet reviewed', tone: 'mid' },
  uncertain: { label: 'Uncertain', tone: 'low' },
  legacy_unsourced: { label: 'No source', tone: 'low' },
  text: { label: 'Text search hit · not reviewed', tone: 'plain' },
}

const ORDER = ['legacy_unsourced', 'uncertain', 'text', 'draft', 'self_checked', 'edited', 'accepted']

export function weakest(statuses: string[]): string {
  const seen = statuses.filter((s) => ORDER.includes(s))
  if (!seen.length) return ''
  return seen.reduce((a, b) => (ORDER.indexOf(a) <= ORDER.indexOf(b) ? a : b))
}

// Where the knowledge-base facts came from (api.py: facts / facts_backend).
export function factsLabel(backend: string): string {
  if (backend === 'neo4j') return 'Facts: Neo4j knowledge graph'
  if (backend === 'sheet') return 'Facts: spreadsheet (Neo4j not in use)'
  return `Facts: ${backend}`
}

export const STEPS = [
  { title: 'Safety', detail: 'red flags & who is asking' },
  { title: 'Names', detail: 'Giloy · अमृता · amṛtā → Guḍūcī' },
  { title: 'Search', detail: 'verses + knowledge graph' },
  { title: 'AyurParam', detail: 'writes from evidence only' },
  { title: 'Verify', detail: 'every sentence vs its source' },
]
