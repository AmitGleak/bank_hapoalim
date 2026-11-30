import { Link, useNavigate } from 'react-router'

import { EmptyState, ErrorAlert, Loading } from '../components/Feedback'
import { formatDateTime, shortId } from '../lib/format'
import { useMe } from '../users/UserContext'
import { useImports } from './api'
import { UploadCard } from './UploadCard'

export function ImportsPage() {
  const me = useMe()
  const isOps = me.data?.role === 'ops'
  const imports = useImports(isOps)
  const navigate = useNavigate()

  if (me.isPending) return <Loading />
  if (me.isError) return <div className="page"><ErrorAlert error={me.error} /></div>

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Imports</h1>
          <p>Load deposit files and review how each row was handled.</p>
        </div>
      </div>

      {!isOps ? (
        <div className="alert alert-info">
          Only operations users can import files and view import batches. Switch to <strong>ops</strong> in the
          header, or go to <Link to="/deposits">Deposits</Link> to process your branch's pending deposits.
        </div>
      ) : (
        <>
          <UploadCard />
          <section className="card">
            <div className="card-head">
              <h2>Import batches</h2>
            </div>
            {imports.isPending ? (
              <Loading />
            ) : imports.isError ? (
              <ErrorAlert error={imports.error} />
            ) : imports.data.length === 0 ? (
              <EmptyState>No files imported yet.</EmptyState>
            ) : (
              <div className="table-wrap">
                <table className="data">
                  <thead>
                    <tr>
                      <th>Uploaded</th>
                      <th>File</th>
                      <th>By</th>
                      <th className="num">Rows</th>
                      <th className="num">Invalid</th>
                      <th>Batch</th>
                    </tr>
                  </thead>
                  <tbody>
                    {imports.data.map((b) => (
                      <tr key={b.batch_id} className="clickable" onClick={() => navigate(`/imports/${b.batch_id}`)}>
                        <td className="mono">{formatDateTime(b.created_at)}</td>
                        <td>
                          <Link to={`/imports/${b.batch_id}`} onClick={(e) => e.stopPropagation()}>
                            {b.filename}
                          </Link>
                        </td>
                        <td>{b.uploaded_by}</td>
                        <td className="num mono">{b.total_rows}</td>
                        <td className="num mono">{b.invalid}</td>
                        <td className="mono faint">{shortId(b.batch_id)}</td>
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
