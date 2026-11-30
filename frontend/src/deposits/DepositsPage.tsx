import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'

import { DEPOSIT_STATUSES, StatusBadge, statusMeta } from '../components/badges'
import { EmptyState, ErrorAlert, Loading } from '../components/Feedback'
import { StatTile } from '../components/StatTile'
import { BRANCH_LABELS, branchLabel, t } from '../i18n/he'
import { formatDate, formatMoney } from '../lib/format'
import { useDebounced, useWatchWindow } from '../lib/hooks'
import { canProcess, useMe } from '../users/UserContext'
import { useDeposits, usePendingDeposits } from './api'
import { PendingPanel } from './PendingPanel'

export function DepositsPage() {
  const me = useMe()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const status = params.get('status') ?? undefined
  const [search, setSearch] = useState('')
  const q = useDebounced(search)
  const [watching, watch] = useWatchWindow()
  const tx = t.deposits

  const mayProcess = canProcess(me.data?.role)
  const list = useDeposits({ status, q }, watching)
  const pending = usePendingDeposits(mayProcess, watching)

  function setStatus(next: string | undefined) {
    setParams(next ? { status: next } : {}, { replace: true })
  }

  if (me.isPending) return <Loading />
  if (me.isError) return <div className="page"><ErrorAlert error={me.error} /></div>

  const data = list.data
  const scope = data?.scope ?? me.data.branch_id ?? 'ALL'

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>{tx.title}</h1>
          <p>{tx.subtitle(branchLabel(scope === 'ALL' ? null : scope))}</p>
        </div>
      </div>

      {data && (
        <div className="grid-tiles">
          {DEPOSIT_STATUSES.map((s) => (
            <StatTile
              key={s}
              label={statusMeta(s).label}
              value={data.counts_by_status[s] ?? 0}
              tone={statusMeta(s).tone}
              pressed={status === s}
              onClick={() => setStatus(status === s ? undefined : s)}
            />
          ))}
        </div>
      )}

      {mayProcess && pending.data && pending.data.items.length > 0 && (
        <PendingPanel pending={pending.data.items} branch={me.data.branch_id} onQueued={watch} />
      )}

      <section className="card">
        <div className="card-head">
          <div className="row" role="group" aria-label={tx.filterByStatus}>
            <button type="button" className="chip" aria-pressed={!status} onClick={() => setStatus(undefined)}>
              {tx.all}
            </button>
            {DEPOSIT_STATUSES.map((s) => (
              <button
                key={s}
                type="button"
                className="chip"
                aria-pressed={status === s}
                onClick={() => setStatus(status === s ? undefined : s)}
              >
                {statusMeta(s).label}
              </button>
            ))}
          </div>
          <input
            className="input"
            type="search"
            placeholder={tx.search}
            aria-label={tx.search}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        {list.isPending ? (
          <Loading />
        ) : list.isError ? (
          <ErrorAlert error={list.error} />
        ) : data!.items.length === 0 ? (
          <EmptyState>{status || q ? tx.noMatch : tx.noneYet}</EmptyState>
        ) : (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th>{tx.cols.deposit}</th>
                  <th>{tx.cols.customer}</th>
                  <th>{tx.cols.branch}</th>
                  <th className="num">{tx.cols.amount}</th>
                  <th>{tx.cols.received}</th>
                  <th>{tx.cols.status}</th>
                  <th>{tx.cols.decision}</th>
                </tr>
              </thead>
              <tbody>
                {data!.items.map((d) => (
                  <tr
                    key={d.deposit_id}
                    className="clickable"
                    onClick={() => navigate(`/deposits/${encodeURIComponent(d.deposit_id)}`)}
                  >
                    <td className="mono">
                      <strong>
                        <bdi>{d.deposit_id}</bdi>
                      </strong>
                    </td>
                    <td className="mono">
                      <bdi>{d.customer_id}</bdi>
                    </td>
                    <td>{BRANCH_LABELS[d.branch_id] ?? d.branch_id}</td>
                    <td className="num mono">
                      <bdi>{formatMoney(d.amount, d.currency)}</bdi>
                    </td>
                    <td className="mono">{formatDate(d.received_date)}</td>
                    <td>
                      <StatusBadge status={d.status} />
                    </td>
                    <td className="reason">{d.decision_reason ?? <span className="faint">—</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {data!.total > data!.items.length && <p className="faint">{tx.showing(data!.items.length, data!.total)}</p>}
          </div>
        )}
      </section>
    </div>
  )
}
