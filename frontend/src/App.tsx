import { Link, Navigate, createBrowserRouter } from 'react-router'
import { RouterProvider } from 'react-router/dom'

import { Layout } from './components/Layout'
import { DepositDetailPage } from './deposits/DepositDetailPage'
import { DepositsPage } from './deposits/DepositsPage'
import { ImportDetailPage } from './imports/ImportDetailPage'
import { ImportsPage } from './imports/ImportsPage'

function NotFound() {
  return (
    <div className="page">
      <h1>Page not found</h1>
      <p>
        <Link to="/deposits">Go to deposits</Link>
      </p>
    </div>
  )
}

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { index: true, element: <Navigate to="/deposits" replace /> },
      { path: 'imports', element: <ImportsPage /> },
      { path: 'imports/:batchId', element: <ImportDetailPage /> },
      { path: 'deposits', element: <DepositsPage /> },
      { path: 'deposits/:depositId', element: <DepositDetailPage /> },
      { path: '*', element: <NotFound /> },
    ],
  },
])

export default function App() {
  return <RouterProvider router={router} />
}
