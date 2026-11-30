import { useState } from 'react'
import { Link, useParams } from 'react-router'

import { OutcomeBadge, ROW_OUTCOMES, type RowOutcome } from '../components/badges'
import { EmptyState, ErrorAlert, Loading } from '../components/Feedback'
import { StatTile } from '../components/StatTile'
import { OUTCOME_LABELS, t } from '../i18n/he'
import { shortId } from '../lib/format'
import { useImport } from './api'

export function ImportDetailPage() {
  const { batchId = '' } = useParams()
  const batch = useImport(batchId)
  const [filter, setFilter] = useState<RowOutcome | null>(null)
  const tx = t.importDetail

  if (batch.isPending) return <Loading />
  if (batch.isError) {
    return (
      <div className="page">
        <Link to="/imports" className="breadcrumb">{tx.back}</Link>
        <ErrorAlert error={batch.error} notFound={tx.notFound} />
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
      <Link to="/imports" className="breadcrumb">{tx.back}</Link>
      <div className="page-head">
        <div>
          <h1>
            {tx.batch} <bdi className="mono">{shortId(b.batch_id)}</bdi>
          </h1>
          <p>{tx.meta(b.filename, b.uploaded_by, b.total_rows)}</p>
        </div>
        {b.complete ? (
          <span className="badge badge-success">{tx.complete}</span>
        ) : (
          <span className="badge badge-info">
            <span className="spinner" aria-hidden /> {tx.inProgress}
          </span>
        )}
      </div>

      <div className="grid-tiles">
        <StatTile label={tx.tiles.accepted} value={b.accepted} tone="success" />
        <StatTile label={tx.tiles.duplicates} value={b.duplicates} tone="neutral" />
        <StatTile label={tx.tiles.conflicts} value={b.conflicts} tone="warning" />
        <StatTile label={tx.tiles.invalid} value={b.invalid} tone="danger" />
        <StatTile label={tx.tiles.pending} value={b.pending} tone="info" />
      </div>

      {!b.complete && (
        <div className="progress" aria-label={tx.progressLabel}>
          <span style={{ width: `${(handled / Math.max(b.total_rows, 1)) * 100}%` }} />
        </div>
      )}
      {b.complete && b.accepted > 0 && (
        <div className="alert alert-info">
          {tx.acceptedNote(b.accepted)}
          <Link to="/deposits">{t.nav.deposits}</Link>.
        </div>
      )}

      <section className="card">
        <div className="card-head">
          <h2>{tx.rowResults}</h2>
          <div className="row" role="group" aria-label={tx.filterByOutcome}>
            <button type="button" className="chip" aria-pressed={filter === null} onClick={() => setFilter(null)}>
              {tx.all} {b.rows.length}
            </button>
            {ROW_OUTCOMES.map((o) => (
              <button
                key={o}
                type="button"
                className="chip"
                aria-pressed={filter === o}
                onClick={() => setFilter(filter === o ? null : o)}
              >
                {OUTCOME_LABELS[o]} {countFor[o]}
              </button>
            ))}
          </div>
        </div>
        {rows.length === 0 ? (
          <EmptyState>{b.complete ? tx.noRowsWithOutcome : tx.waitingRows}</EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th className="num">{tx.cols.row}</th>
                  <th>{tx.cols.depositId}</th>
                  <th>{tx.cols.outcome}</th>
                  <th>{tx.cols.reason}</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.row_number}>
                    <td className="num mono">{r.row_number}</td>
                    <td className="mono">{r.deposit_id ? <bdi>{r.deposit_id}</bdi> : <span className="faint">{tx.missingId}</span>}</td>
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
