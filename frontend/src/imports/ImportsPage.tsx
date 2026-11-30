import { Link, useNavigate } from 'react-router'

import { EmptyState, ErrorAlert, Loading } from '../components/Feedback'
import { t } from '../i18n/he'
import { formatDateTime, shortId } from '../lib/format'
import { useMe } from '../users/UserContext'
import { useImports } from './api'
import { UploadCard } from './UploadCard'

export function ImportsPage() {
  const me = useMe()
  const isOps = me.data?.role === 'ops'
  const imports = useImports(isOps)
  const navigate = useNavigate()
  const cols = t.imports.cols

  if (me.isPending) return <Loading />
  if (me.isError) return <div className="page"><ErrorAlert error={me.error} /></div>

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>{t.imports.title}</h1>
          <p>{t.imports.subtitle}</p>
        </div>
      </div>

      {!isOps ? (
        <div className="alert alert-info">
          {t.imports.opsOnly}
          <Link to="/deposits">{t.nav.deposits}</Link>
          {t.imports.opsOnlySuffix}
        </div>
      ) : (
        <>
          <UploadCard />
          <section className="card">
            <div className="card-head">
              <h2>{t.imports.batchesTitle}</h2>
            </div>
            {imports.isPending ? (
              <Loading />
            ) : imports.isError ? (
              <ErrorAlert error={imports.error} />
            ) : imports.data.length === 0 ? (
              <EmptyState>{t.imports.noBatches}</EmptyState>
            ) : (
              <div className="table-wrap">
                <table className="data">
                  <thead>
                    <tr>
                      <th>{cols.uploaded}</th>
                      <th>{cols.file}</th>
                      <th>{cols.by}</th>
                      <th className="num">{cols.rows}</th>
                      <th className="num">{cols.invalid}</th>
                      <th>{cols.batch}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {imports.data.map((b) => (
                      <tr key={b.batch_id} className="clickable" onClick={() => navigate(`/imports/${b.batch_id}`)}>
                        <td className="mono">{formatDateTime(b.created_at)}</td>
                        <td>
                          <Link to={`/imports/${b.batch_id}`} onClick={(e) => e.stopPropagation()}>
                            <bdi>{b.filename}</bdi>
                          </Link>
                        </td>
                        <td>{b.uploaded_by}</td>
                        <td className="num mono">{b.total_rows}</td>
                        <td className="num mono">{b.invalid}</td>
                        <td className="mono faint">
                          <bdi>{shortId(b.batch_id)}</bdi>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  )
}
