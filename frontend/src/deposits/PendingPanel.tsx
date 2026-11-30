import { useState } from 'react'

import { useToast } from '../components/Toasts'
import { branchLabel, t } from '../i18n/he'
import { shortId } from '../lib/format'
import { groupByBatch, useProcessBatch, type Deposit } from './api'

interface PendingPanelProps {
  pending: Deposit[]
  branch: string | null | undefined
  onQueued: () => void
}

/** Explicit banker action: process the PENDING deposits of a batch (server limits it to the user's branch). */
export function PendingPanel({ pending, branch, onQueued }: PendingPanelProps) {
  const process = useProcessBatch()
  const toast = useToast()
  const tx = t.deposits.pending
  // Deposits this panel already queued. They stay PENDING until the consumer picks them
  // up, so without this they would be offered for processing a second time.
  const [queuedIds, setQueuedIds] = useState<Set<string>>(new Set())
  const waiting = pending.filter((d) => queuedIds.has(d.deposit_id))
  const groups = groupByBatch(pending.filter((d) => !queuedIds.has(d.deposit_id)))

  function run(batchId: string) {
    process.mutate(batchId, {
      onSuccess: (res) => {
        setQueuedIds((prev) => new Set([...prev, ...res.queued, ...res.already_in_flight]))
        onQueued()
        if (res.queued.length > 0) toast.success(tx.queued(res.queued.length))
        else if (res.already_in_flight.length > 0) toast.info(tx.inFlight(res.already_in_flight.length))
        else toast.info(tx.nothing)
      },
      onError: (err) => toast.error(tx.failed(err.message)),
    })
  }

  return (
    <section className="card pending-panel">
      <div className="card-head">
        <h2>{tx.title}</h2>
        <span className="faint">{branch ? branchLabel(branch) : ''}</span>
      </div>
      <ul className="pending-list">
        {groups.map((g) => {
          const busy = process.isPending && process.variables === g.batchId
          return (
            <li key={g.batchId}>
              <div>
                <strong>{tx.count(g.deposits.length)}</strong>
                <span className="faint">
                  {' · '}
                  {tx.batch} <bdi className="mono">{shortId(g.batchId)}</bdi>
                  {' · '}
                  <bdi>{g.deposits.map((d) => d.deposit_id).join(', ')}</bdi>
                </span>
              </div>
              <button type="button" className="btn btn-primary" disabled={process.isPending} onClick={() => run(g.batchId)}>
                {busy ? (
                  <>
                    <span className="spinner" aria-hidden /> {tx.queuing}
                  </>
                ) : (
                  tx.process(g.deposits.length)
                )}
              </button>
            </li>
          )
        })}
        {waiting.length > 0 && (
          <li className="pending-waiting">
            <div>
              <span className="spinner" aria-hidden /> <strong>{tx.queuedRow(waiting.length)}</strong>
              <span className="faint">
                {' · '}
                {tx.waiting}
                {' · '}
                <bdi>{waiting.map((d) => d.deposit_id).join(', ')}</bdi>
              </span>
            </div>
          </li>
        )}
      </ul>
    </section>
  )
}
