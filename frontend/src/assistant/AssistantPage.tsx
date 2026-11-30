import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router'

import { useToast } from '../components/Toasts'
import { t } from '../i18n/he'
import { AnswerText } from './AnswerText'
import { useAsk, type AskResponse } from './api'

interface Turn {
  role: 'user' | 'assistant'
  content: string
  response?: AskResponse
}

const HISTORY_TURNS = 6 // previous turns sent back as conversation context

export function AssistantPage() {
  const [params, setParams] = useSearchParams()
  const depositId = params.get('deposit') ?? undefined
  const [turns, setTurns] = useState<Turn[]>([])
  const [draft, setDraft] = useState('')
  const ask = useAsk()
  const toast = useToast()
  const endRef = useRef<HTMLDivElement>(null)
  const tx = t.assistant

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' })
  }, [turns.length, ask.isPending])

  function send(question: string) {
    const q = question.trim()
    if (!q || ask.isPending) return
    const history = turns.slice(-HISTORY_TURNS).map(({ role, content }) => ({ role, content }))
    setTurns((prev) => [...prev, { role: 'user', content: q }])
    setDraft('')
    ask.mutate(
      { question: q, deposit_id: depositId ?? null, history },
      {
        onSuccess: (res) => setTurns((prev) => [...prev, { role: 'assistant', content: res.answer, response: res }]),
        onError: (err) => toast.error(tx.failed(err.message)),
      },
    )
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>{tx.title}</h1>
          <p>{tx.subtitle}</p>
        </div>
        {turns.length > 0 && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setTurns([])}>
            {tx.newChat}
          </button>
        )}
      </div>

      <section className="card chat">
        <div className="chat-log" aria-live="polite">
          {turns.length === 0 && !ask.isPending && <p className="empty">{tx.empty}</p>}
          {turns.map((turn, i) =>
            turn.role === 'user' ? (
              <div key={i} className="bubble bubble-user">
                <div className="bubble-author">{tx.you}</div>
                <div className="answer-text">{turn.content}</div>
              </div>
            ) : (
              <AssistantBubble key={i} response={turn.response!} />
            ),
          )}
          {ask.isPending && (
            <div className="bubble bubble-assistant">
              <div className="bubble-author">{tx.assistantName}</div>
              <span className="spinner" aria-hidden /> {tx.asking}
            </div>
          )}
          <div ref={endRef} />
        </div>

        <div className="chat-suggestions" role="group" aria-label={tx.suggestions}>
          {tx.examples.map((q) => (
            <button key={q} type="button" className="chip" disabled={ask.isPending} onClick={() => send(q)}>
              {q}
            </button>
          ))}
        </div>

        <form
          className="chat-input"
          onSubmit={(e) => {
            e.preventDefault()
            send(draft)
          }}
        >
          {depositId && (
            <span className="badge badge-info context-chip">
              {tx.depositContext} <bdi className="mono">{depositId}</bdi>
              <button
                type="button"
                className="chip-x"
                aria-label={tx.clearContext}
                onClick={() => setParams({}, { replace: true })}
              >
                ×
              </button>
            </span>
          )}
          <textarea
            className="textarea"
            rows={2}
            placeholder={tx.placeholder}
            aria-label={tx.placeholder}
            value={draft}
            maxLength={2000}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                send(draft)
              }
            }}
          />
          <button type="submit" className="btn btn-primary" disabled={ask.isPending || !draft.trim()}>
            {ask.isPending ? tx.asking : tx.ask}
          </button>
        </form>
      </section>
    </div>
  )
}

function AssistantBubble({ response }: { response: AskResponse }) {
  const tx = t.assistant
  const verified = new Set(response.citations.map((c) => c.label))
  return (
    <div className="bubble bubble-assistant">
      <div className="bubble-author">{tx.assistantName}</div>
      <AnswerText answer={response.answer} verified={verified} />

      {response.citations.length > 0 && (
        <div className="sources">
          <span className="faint">{tx.sources}:</span>
          {response.citations.map((c) => (
            <span key={c.label} className="badge badge-outline" title={`${c.title} — ${c.section_title}`}>
              <bdi dir="ltr">{c.label}</bdi> · {c.section_title}
              {c.status === 'ARCHIVED' && <span className="badge badge-warning">{tx.archived}</span>}
            </span>
          ))}
        </div>
      )}
      {response.dropped_citations.length > 0 && (
        <p className="faint">
          {tx.unverified}: <bdi dir="ltr">{response.dropped_citations.join(', ')}</bdi>
        </p>
      )}

      <details className="trace">
        <summary>
          {tx.trace} ({response.trace.length})
        </summary>
        {response.trace.length === 0 ? (
          <p className="faint">{tx.noTools}</p>
        ) : (
          <ol>
            {response.trace.map((step, i) => (
              <li key={i} className={step.ok ? '' : 'trace-miss'}>
                <strong>{tx.toolNames[step.tool] ?? step.tool}</strong>{' '}
                <code dir="ltr">
                  {step.tool}({JSON.stringify(step.input)})
                </code>
                <div className="faint">
                  {step.ok ? '✓' : '∅'} {step.summary} · {step.duration_ms}ms
                </div>
              </li>
            ))}
          </ol>
        )}
        <p className="faint mono" dir="ltr">
          {response.model} · {response.iterations} turns · {response.usage.input_tokens ?? 0} in /{' '}
          {response.usage.output_tokens ?? 0} out
        </p>
      </details>
    </div>
  )
}
