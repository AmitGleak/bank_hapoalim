import { ApiError } from '../api/client'

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="empty">
      <span className="spinner" aria-hidden /> {label}
    </div>
  )
}

export function EmptyState({ children }: { children: React.ReactNode }) {
  return <div className="empty">{children}</div>
}

export function ErrorAlert({ error, notFound }: { error: unknown; notFound?: string }) {
  const message =
    error instanceof ApiError && error.status === 404 && notFound ? notFound : (error as Error)?.message ?? 'Error'
  return (
    <div className="alert alert-error" role="alert">
      {message}
    </div>
  )
}
