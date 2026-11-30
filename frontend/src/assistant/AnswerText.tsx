const CITATION_RE = /\[\s*(DEP-[A-Z]+\s+v\d+\s*§\s*\d+)\s*\]/g

export type AnswerPart = { kind: 'text'; text: string } | { kind: 'cite'; label: string }

/** Split an answer into text and citation markers like [DEP-POLICY v3 §2]. */
export function splitCitations(answer: string): AnswerPart[] {
  const parts: AnswerPart[] = []
  let last = 0
  for (const m of answer.matchAll(CITATION_RE)) {
    if (m.index > last) parts.push({ kind: 'text', text: answer.slice(last, m.index) })
    parts.push({ kind: 'cite', label: m[1].replace(/\s+/g, ' ').replace('§ ', '§') })
    last = m.index + m[0].length
  }
  if (last < answer.length) parts.push({ kind: 'text', text: answer.slice(last) })
  return parts
}

/**
 * Hebrew answer text with inline citation chips. Markers are isolated in <bdi> so the
 * Latin document IDs don't reorder the surrounding right-to-left text.
 */
export function AnswerText({ answer, verified }: { answer: string; verified: Set<string> }) {
  return (
    <div className="answer-text">
      {splitCitations(answer).map((p, i) =>
        p.kind === 'text' ? (
          <span key={i}>{p.text}</span>
        ) : (
          <bdi key={i} className={`cite${verified.has(p.label) ? '' : ' cite-unverified'}`} dir="ltr">
            {p.label}
          </bdi>
        ),
      )}
    </div>
  )
}
