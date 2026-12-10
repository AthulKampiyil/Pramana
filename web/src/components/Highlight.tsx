import type { ReactNode } from 'react'

const esc = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/** `text` with every whole-word occurrence of `words` wrapped in <mark className={cls}> (case-insensitive). */
export function Highlight({ text, words, cls = 'hit' }: { text: string; words?: string[]; cls?: string }): ReactNode {
  // NFC on both sides: IAST/Devanagari can arrive precomposed or with separate combining marks
  const list = [...new Set((words ?? []).map((w) => w.trim().normalize('NFC')).filter((w) => w.length > 1))].sort(
    (a, b) => b.length - a.length,
  )
  if (!text || !list.length) return text
  const re = new RegExp(`(?<![\\p{L}\\p{M}\\p{N}])(${list.map(esc).join('|')})(?![\\p{L}\\p{M}\\p{N}])`, 'giu')
  const parts = text.normalize('NFC').split(re)
  return parts.map((p, i) =>
    i % 2 === 1 ? (
      <mark key={i} className={cls}>
        {p}
      </mark>
    ) : (
      p
    ),
  )
}
