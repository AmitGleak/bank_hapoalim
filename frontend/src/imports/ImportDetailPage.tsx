import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { OutcomeBadge, ROW_OUTCOMES, type RowOutcome } from '../components/badges'
import { EmptyState, ErrorAlert, Loading } from '../components/Feedback'
import { StatTile } from '../components/StatTile'
import { shortId } from '../lib/format'
import { useImport } from './api'

export function ImportDetailPage() {
  const { batchId = '' } = useParams()
  const batch = useImport(batchId)
  const [filter, setFilter] = useState<RowOutcome | null>(null)

  if (batch.isPending) return <Loading />
  if (batch.isError) {
    return (
      <div className="page">
        <Link to="/imports" className="breadcrumb">← Imports</Link>
        <ErrorAlert error={batch.error} notFound="Import batch not found." />
      </div>
    )
  }

  const b = batch.data
  const handled = b.total_rows - b.pending
  const rows = filter ? b.rows.filter((r) => r.outcome === filter) : b.rows
  const countFor: Record<RowOutcome, number> = {
    ACCEPTED: b.accepted,
    DUPLICATE: b.duplicates,
    CONFLICT: b.conflicts,
    INVALID: b.invalid,
  }

  return (
    <div className="page">
      <Link to="/imports" className="breadcrumb">← Imports</Link>
      <div className="page-head">
        <div>
          <h1>
            Batch <span className="mono">{shortId(b.batch_id)}</span>
          </h1>
          <p>
            {b.filename} · uploaded by {b.uploaded_by} · {b.total_rows} rows
          </p>
        </div>
        {b.complete ? (
          <span className="badge badge-success">Import complete</span>
        ) : (
          <span className="badge badge-info">
            <span className="spinner" aria-hidden /> Processing rows…
          </span>
        )}
      </div>

      <div className="grid-tiles">
        <StatTile label="Accepted" value={b.accepted} tone="success" />
        <StatTile label="Duplicates" value={b.duplicates} tone="neutral" />
        <StatTile label="Conflicts" value={b.conflicts} tone="warning" />
        <StatTile label="Invalid" value={b.invalid} tone="danger" />
        <StatTile label="Pending" value={b.pending} tone="info" />
      </div>

      {!b.complete && (
        <div className="progress" aria-label="Rows handled">
          <span style={{ width: `${(handled / Math.max(b.total_rows, 1)) * 100}%` }} />
        </div>
      )}
      {b.complete && b.accepted > 0 && (
        <div className="alert alert-info">
          {b.accepted} accepted deposits are now <strong>Pending</strong>. A banker of each deposit's branch
          processes them from the <Link to="/deposits">Deposits</Link> screen.
        </div>
      )}

      <section className="card">
        <div className="card-head">
          <h2>Row results</h2>
          <div className="row" role="group" aria-label="Filter by outcome">
            <button type="button" className="chip" aria-pressed={filter === null} onClick={() => setFilter(null)}>
              All {b.rows.length}
            </button>
            {ROW_OUTCOMES.map((o) => (
              <button
                key={o}
                type="button"
                className="chip"
                aria-pressed={filter === o}
                onClick={() => setFilter(filter === o ? null : o)}
              >
                {o.charAt(0) + o.slice(1).toLowerCase()} {countFor[o]}
              </button>
            ))}
          </div>
        </div>
        {rows.length === 0 ? (
          <EmptyState>{b.complete ? 'No rows with this outcome.' : 'Waiting for rows to be processed…'}</EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th className="num">Row</th>
                  <th>Deposit ID</th>
                  <th>Outcome</th>
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.row_number}>
                    <td className="num mono">{r.row_number}</td>
                    <td className="mono">{r.deposit_id ?? <span className="faint">(missing)</span>}</td>
                    <td>
                      <OutcomeBadge outcome={r.outcome} />
                    </td>
                    <td className="reason">{r.reason ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
