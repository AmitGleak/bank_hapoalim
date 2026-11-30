import type { components } from './schema'

/** Response/request models generated from the backend's OpenAPI document (`npm run gen:api`). */
export type Schemas = components['schemas']

export const API_BASE = '/api' // proxied to FastAPI by Vite (see vite.config.ts)

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

interface FetchOptions {
  /** Demo identity, sent as X-User. The server derives role and branch from it. */
  user: string
  method?: 'GET' | 'POST'
  body?: FormData | object
  signal?: AbortSignal
}

/** FastAPI errors are `{detail: string}` or, for validation errors, `{detail: [{msg, loc}]}`. */
function errorMessage(status: number, payload: unknown): string {
  const detail = (payload as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((d: { msg?: string; loc?: unknown[] }) => [d.loc?.slice(1).join('.'), d.msg].filter(Boolean).join(': '))
      .join('; ')
  }
  return `Request failed (${status})`
}

export async function apiFetch<T>(path: string, { user, method = 'GET', body, signal }: FetchOptions): Promise<T> {
  const headers: Record<string, string> = { 'X-User': user }
  let payload: BodyInit | undefined
  if (body instanceof FormData) {
    payload = body // browser sets the multipart boundary
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }

  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, { method, headers, body: payload, signal })
  } catch (err) {
    if ((err as Error).name === 'AbortError') throw err
    throw new ApiError(0, 'Cannot reach the API. Is the backend running?')
  }

  const text = await response.text()
  const data: unknown = text ? safeJson(text) : null
  if (!response.ok) {
    throw new ApiError(response.status, errorMessage(response.status, data))
  }
  return data as T
}

function safeJson(text: string): unknown {
  try {
    return JSON.parse(text)
  } catch {
    return { detail: text }
  }
}
