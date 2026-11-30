import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { UserProvider } from './UserContext'
import { UserSwitcher } from './UserSwitcher'

const ME = {
  ops: { username: 'ops', role: 'ops', branch_id: null },
  banker: { username: 'banker', role: 'banker', branch_id: 'NORTH' },
  manager: { username: 'manager', role: 'manager', branch_id: 'SOUTH' },
} as const

function setup() {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (_url, init) => {
    const user = (init?.headers as Record<string, string>)['X-User'] as keyof typeof ME
    return new Response(JSON.stringify(ME[user]), { status: 200 })
  })
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <UserProvider>
        <UserSwitcher />
      </UserProvider>
    </QueryClientProvider>,
  )
  return queryClient
}

describe('UserSwitcher', () => {
  it('shows the role and branch resolved by the server', async () => {
    setup()
    expect(await screen.findByText('ops · all branches')).toBeInTheDocument()
  })

  it('clears cached data and remembers the identity when switching', async () => {
    const queryClient = setup()
    await screen.findByText('ops · all branches')
    queryClient.setQueryData(['ops', 'deposits', 'list', {}], { items: ['secret'] })

    await userEvent.selectOptions(screen.getByLabelText('Signed in as'), 'banker')

    expect(queryClient.getQueryData(['ops', 'deposits', 'list', {}])).toBeUndefined()
    expect(localStorage.getItem('deposit-ops.user')).toBe('banker')
    await waitFor(() => expect(screen.getByText('banker · NORTH')).toBeInTheDocument())
  })
})
