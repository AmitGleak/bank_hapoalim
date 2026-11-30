import { Link, Navigate, createBrowserRouter } from 'react-router'
import { RouterProvider } from 'react-router/dom'

import { AssistantPage } from './assistant/AssistantPage'
import { Layout } from './components/Layout'
import { DepositDetailPage } from './deposits/DepositDetailPage'
import { DepositsPage } from './deposits/DepositsPage'
import { ImportDetailPage } from './imports/ImportDetailPage'
import { ImportsPage } from './imports/ImportsPage'
import { t } from './i18n/he'

function NotFound() {
  return (
    <div className="page">
      <h1>{t.notFoundPage}</h1>
      <p>
        <Link to="/deposits">{t.goToDeposits}</Link>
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
      { path: 'assistant', element: <AssistantPage /> },
      { path: '*', element: <NotFound /> },
    ],
  },
])

export default function App() {
  return <RouterProvider router={router} />
}
