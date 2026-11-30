import { Link, useParams } from 'react-router'

import { StatusBadge } from '../components/badges'
import { EmptyState, ErrorAlert, Loading } from '../components/Feedback'
import { useToast } from '../components/Toasts'
import { ATTEMPT_KIND_LABELS, ATTEMPT_STATE_LABELS, BRANCH_LABELS, t } from '../i18n/he'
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
  const tx = t.depositDetail

  if (deposit.isPending) return <Loading />
  if (deposit.isError) {
    return (
      <div className="page">
        <Link to="/deposits" className="breadcrumb">{tx.back}</Link>
        <ErrorAlert error={deposit.error} notFound={tx.notFound} />
      </div>
    )
  }

  const d = deposit.data

  function onRetry() {
    retry.mutate(d.deposit_id, {
      onSuccess: () => toast.success(tx.retryQueued(d.deposit_id)),
      onError: (err) => toast.error(tx.retryFailed(err.message)),
    })
  }

  return (
    <div className="page">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <Link to="/deposits" className="breadcrumb">{tx.back}</Link>
        <Link to={`/assistant?deposit=${encodeURIComponent(d.deposit_id)}`} className="btn btn-secondary btn-sm">
          {tx.askAssistant}
        </Link>
      </div>

      <section className="card detail-hero">
        <div>
          <div className="faint">{tx.deposit}</div>
          <h1 className="mono">
            <bdi>{d.deposit_id}</bdi>
          </h1>
          <div className="row" style={{ marginTop: 8 }}>
            <StatusBadge status={d.status} />
            {live && <span className="faint">{tx.updating}</span>}
          </div>
        </div>
        <div className="detail-amount">
          <div className="faint">{tx.amount}</div>
          <div className="mono">
            <bdi>{formatMoney(d.amount, d.currency)}</bdi>
          </div>
        </div>
      </section>

      <div className="detail-grid">
        <section className="card">
          <h2>{tx.details}</h2>
          <dl className="fields">
            <dt>{tx.fields.customer}</dt>
            <dd className="mono">
              <bdi>{d.customer_id}</bdi>
            </dd>
            <dt>{tx.fields.branch}</dt>
            <dd>{BRANCH_LABELS[d.branch_id] ?? d.branch_id}</dd>
            <dt>{tx.fields.currency}</dt>
            <dd>{d.currency}</dd>
            <dt>{tx.fields.received}</dt>
            <dd>{formatDate(d.received_date)}</dd>
            <dt>{tx.fields.imported}</dt>
            <dd>{tx.importedFrom(shortId(d.batch_id), d.source_row)}</dd>
            <dt>{tx.fields.lastUpdate}</dt>
            <dd>{formatDateTime(d.updated_at)}</dd>
          </dl>
        </section>

        <section className="card">
          <h2>{tx.decision}</h2>
          {d.decision_reason ? (
            <div className="decision">
              <p>{d.decision_reason}</p>
              {d.policy_ref && (
                <span className="badge badge-outline">
                  <bdi>{d.policy_ref}</bdi>
                </span>
              )}
            </div>
          ) : (
            <p className="muted">{d.status === 'PENDING' ? tx.notProcessed : tx.noDecision}</p>
          )}
          {d.status === 'FAILED' && (
            <div className="retry-box">
              {d.can_retry ? (
                <button type="button" className="btn btn-primary" disabled={retry.isPending} onClick={onRetry}>
                  {retry.isPending ? (
                    <>
                      <span className="spinner" aria-hidden /> {tx.retrying}
                    </>
                  ) : (
                    tx.retry
                  )}
                </button>
              ) : !canProcess(me.data?.role) ? (
                <p className="faint">{tx.onlyBankers}</p>
              ) : (
                <p className="faint">{tx.retryInFlight}</p>
              )}
            </div>
          )}
        </section>
      </div>

      <section className="card">
        <div className="card-head">
          <h2>{tx.history}</h2>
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
          <h2>{tx.attempts}</h2>
        </div>
        {d.attempts.length === 0 ? (
          <EmptyState>{tx.noAttempts}</EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th>{tx.cols.kind}</th>
                  <th>{tx.cols.state}</th>
                  <th>{tx.cols.result}</th>
                  <th>{tx.cols.requestedBy}</th>
                  <th>{tx.cols.requested}</th>
                  <th>{tx.cols.finished}</th>
                </tr>
              </thead>
              <tbody>
                {d.attempts.map((a) => (
                  <tr key={a.attempt_id}>
                    <td>{ATTEMPT_KIND_LABELS[a.kind] ?? a.kind}</td>
                    <td>{ATTEMPT_STATE_LABELS[a.status] ?? a.status}</td>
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
