import { describe, expect, it, vi } from 'vitest'

import { ApiError, apiFetch } from './client'

function mockFetch(status: number, body: unknown) {
  return vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    new Response(body === undefined ? '' : JSON.stringify(body), { status }),
  )
}

/** Await a promise that must reject, and return its ApiError. */
async function failure(promise: Promise<unknown>): Promise<ApiError> {
  return promise.then(
    () => {
      throw new Error("expected the request to fail")
    },
    (e: ApiError) => e,
  )
}

describe('apiFetch', () => {
  it('sends the demo identity as X-User and prefixes /api', async () => {
    const fetchSpy = mockFetch(200, { username: 'banker' })
    const data = await apiFetch<{ username: string }>('/users/me', { user: 'banker' })

    expect(data.username).toBe('banker')
    const [url, init] = fetchSpy.mock.calls[0]
    expect(url).toBe('/api/users/me')
    expect((init!.headers as Record<string, string>)['X-User']).toBe('banker')
    expect(init!.method).toBe('GET')
  })

  it('sends FormData as-is, without a JSON content type', async () => {
    const fetchSpy = mockFetch(202, { batch_id: 'b1' })
    const form = new FormData()
    form.append('file', new Blob(['x']), 'deposits.xlsx')
    await apiFetch('/imports', { user: 'ops', method: 'POST', body: form })

    const init = fetchSpy.mock.calls[0][1]!
    expect(init.body).toBe(form)
    expect((init.headers as Record<string, string>)['Content-Type']).toBeUndefined()
  })

  it('turns a FastAPI error detail into ApiError', async () => {
    mockFetch(409, { detail: 'Only FAILED deposits can be retried (status is COMPLETED)' })
    const err = await failure(apiFetch('/deposits/D1/retry', { user: 'banker', method: 'POST' }))

    expect(err).toBeInstanceOf(ApiError)
    expect(err.status).toBe(409)
    expect(err.message).toBe('Only FAILED deposits can be retried (status is COMPLETED)')
  })

  it('flattens validation errors', async () => {
    mockFetch(422, { detail: [{ loc: ['query', 'status'], msg: 'Input should be PENDING' }] })
    const err = await failure(apiFetch('/deposits?status=X', { user: 'ops' }))
    expect(err.message).toBe('status: Input should be PENDING')
  })

  it('reports an unreachable backend clearly', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))
    const err = await failure(apiFetch('/health', { user: 'ops' }))
    expect(err).toBeInstanceOf(ApiError)
    expect(err.status).toBe(0)
    expect(err.message).toBe('אין חיבור לשרת. האם השרת פועל?')
  })
})
