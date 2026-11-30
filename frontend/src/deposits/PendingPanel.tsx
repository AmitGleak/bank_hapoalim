import { useState } from 'react'

import { useToast } from '../components/Toasts'
import { plural, shortId } from '../lib/format'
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
        if (res.queued.length > 0) {
          toast.success(`Queued ${plural(res.queued.length, 'deposit')} for processing.`)
        } else if (res.already_in_flight.length > 0) {
          toast.info(`${plural(res.already_in_flight.length, 'deposit')} already being processed.`)
        } else {
          toast.info('Nothing left to process in this batch.')
        }
      },
      onError: (err) => toast.error(`Could not start processing: ${err.message}`),
    })
  }

  return (
    <section className="card pending-panel">
      <div className="card-head">
        <h2>Waiting for processing</h2>
        <span className="faint">{branch ? `${branch} branch` : ''}</span>
      </div>
      <ul className="pending-list">
        {groups.map((g) => {
          const busy = process.isPending && process.variables === g.batchId
          return (
            <li key={g.batchId}>
              <div>
                <strong>{plural(g.deposits.length, 'pending deposit')}</strong>
                <span className="faint">
                  {' '}
                  · batch <span className="mono">{shortId(g.batchId)}</span> ·{' '}
                  {g.deposits.map((d) => d.deposit_id).join(', ')}
                </span>
              </div>
              <button type="button" className="btn btn-primary" disabled={process.isPending} onClick={() => run(g.batchId)}>
                {busy ? (
                  <>
                    <span className="spinner" aria-hidden /> Queuing…
                  </>
                ) : (
                  `Process ${plural(g.deposits.length, 'deposit')}`
                )}
              </button>
            </li>
          )
        })}
        {waiting.length > 0 && (
          <li className="pending-waiting">
            <div>
              <span className="spinner" aria-hidden /> <strong>{plural(waiting.length, 'deposit')} queued</strong>
              <span className="faint"> · waiting for the processor · {waiting.map((d) => d.deposit_id).join(', ')}</span>
            </div>
          </li>
        )}
      </ul>
    </section>
  )
}
