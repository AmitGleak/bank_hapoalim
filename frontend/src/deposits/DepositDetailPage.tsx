import { Link, useParams } from 'react-router'

import { StatusBadge } from '../components/badges'
import { EmptyState, ErrorAlert, Loading } from '../components/Feedback'
import { useToast } from '../components/Toasts'
import { formatDate, formatDateTime, formatMoney, shortId } from '../lib/format'
import { canProcess, useMe } from '../users/UserContext'
import { isInFlight, useDeposit, useHistory, useRetry } from './api'
import { StatusTimeline } from './StatusTimeline'

export function DepositDetailPage() {
  const { depositId = '' } = useParams()
  const me = useMe()
  const deposit = useDeposit(depositId)
  const live = isInFlight(deposit.data)
  const history = useHistory(depositId, live, deposit.isSuccess)
  const retry = useRetry()
  const toast = useToast()

  if (deposit.isPending) return <Loading />
  if (deposit.isError) {
    return (
      <div className="page">
        <Link to="/deposits" className="breadcrumb">← Deposits</Link>
        <ErrorAlert error={deposit.error} notFound="Deposit not found, or it belongs to another branch." />
      </div>
    )
  }

  const d = deposit.data

  function onRetry() {
    retry.mutate(d.deposit_id, {
      onSuccess: () => toast.success(`Retry of ${d.deposit_id} queued.`),
      onError: (err) => toast.error(`Retry failed: ${err.message}`),
    })
  }

  return (
    <div className="page">
      <Link to="/deposits" className="breadcrumb">← Deposits</Link>

      <section className="card detail-hero">
        <div>
          <div className="faint">Deposit</div>
          <h1 className="mono">{d.deposit_id}</h1>
          <div className="row" style={{ marginTop: 8 }}>
            <StatusBadge status={d.status} />
            {live && <span className="faint">updating…</span>}
          </div>
        </div>
        <div className="detail-amount">
          <div className="faint">Amount</div>
          <div className="mono">{formatMoney(d.amount, d.currency)}</div>
        </div>
      </section>

      <div className="detail-grid">
        <section className="card">
          <h2>Details</h2>
          <dl className="fields">
            <dt>Customer</dt>
            <dd className="mono">{d.customer_id}</dd>
            <dt>Branch</dt>
            <dd>{d.branch_id}</dd>
            <dt>Currency</dt>
            <dd>{d.currency}</dd>
            <dt>Received</dt>
            <dd>{formatDate(d.received_date)}</dd>
            <dt>Imported</dt>
            <dd>
              batch <span className="mono">{shortId(d.batch_id)}</span>, row {d.source_row}
            </dd>
            <dt>Last update</dt>
            <dd>{formatDateTime(d.updated_at)}</dd>
          </dl>
        </section>

        <section className="card">
          <h2>Decision</h2>
          {d.decision_reason ? (
            <div className="decision">
              <p>{d.decision_reason}</p>
              {d.policy_ref && <span className="badge badge-outline">{d.policy_ref}</span>}
            </div>
          ) : (
            <p className="muted">
              {d.status === 'PENDING'
                ? 'Not processed yet. A banker of this branch starts processing from the Deposits screen.'
                : 'No decision yet.'}
            </p>
          )}
          {d.status === 'FAILED' && (
            <div className="retry-box">
              {d.can_retry ? (
                <button type="button" className="btn btn-primary" disabled={retry.isPending} onClick={onRetry}>
                  {retry.isPending ? (
                    <>
                      <span className="spinner" aria-hidden /> Queuing retry…
                    </>
                  ) : (
                    'Retry processing'
                  )}
                </button>
              ) : !canProcess(me.data?.role) ? (
                <p className="faint">Only a banker or manager of this branch can retry.</p>
              ) : (
                <p className="faint">A retry is already in progress.</p>
              )}
            </div>
          )}
        </section>
      </div>

      <section className="card">
        <div className="card-head">
          <h2>Status history</h2>
        </div>
        {history.isPending ? (
          <Loading />
        ) : history.isError ? (
          <ErrorAlert error={history.error} />
        ) : (
          <StatusTimeline entries={history.data} />
        )}
      </section>

      <section className="card">
        <div className="card-head">
          <h2>Processing attempts</h2>
        </div>
        {d.attempts.length === 0 ? (
          <EmptyState>No processing attempts yet.</EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th>Kind</th>
                  <th>State</th>
                  <th>Result</th>
                  <th>Requested by</th>
                  <th>Requested</th>
                  <th>Finished</th>
                </tr>
              </thead>
              <tbody>
                {d.attempts.map((a) => (
                  <tr key={a.attempt_id}>
                    <td>{a.kind === 'RETRY' ? 'Retry' : 'Process'}</td>
                    <td>{a.status.charAt(0) + a.status.slice(1).toLowerCase()}</td>
                    <td>{a.result ? <StatusBadge status={a.result} live={false} /> : <span className="faint">—</span>}</td>
                    <td>{a.requested_by}</td>
                    <td className="mono">{formatDateTime(a.requested_at)}</td>
                    <td className="mono">{formatDateTime(a.finished_at)}</td>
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
