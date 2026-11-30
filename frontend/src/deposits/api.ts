import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiFetch, type Schemas } from '../api/client'
import { useUser } from '../users/UserContext'

export type Deposit = Schemas['DepositOut']
export type DepositList = Schemas['DepositList']
export type DepositDetail = Schemas['DepositDetail']
export type HistoryEntry = Schemas['HistoryOut']
export type ProcessQueued = Schemas['ProcessQueued']
export type RetryQueued = Schemas['RetryQueued']

const POLL_MS = 1000
const LIST_LIMIT = 500

export interface DepositFilters {
  status?: string
  q?: string
}

function listPath(filters: DepositFilters): string {
  const params = new URLSearchParams({ limit: String(LIST_LIMIT) })
  if (filters.status) params.set('status', filters.status)
  if (filters.q?.trim()) params.set('q', filters.q.trim())
  return `/deposits?${params}`
}

/**
 * Branch-scoped deposit list. Polls while anything is PROCESSING, or while `watch`
 * is set (just after a process/retry request, before the consumer picks it up).
 */
export function useDeposits(filters: DepositFilters, watch = false) {
  const { user } = useUser()
  return useQuery({
    queryKey: [user, 'deposits', 'list', filters],
    queryFn: ({ signal }) => apiFetch<DepositList>(listPath(filters), { user, signal }),
    placeholderData: (previous) => previous, // keep rows visible while filters change
    refetchInterval: (query) =>
      watch || (query.state.data?.counts_by_status.PROCESSING ?? 0) > 0 ? POLL_MS : false,
  })
}

/** All PENDING deposits in scope, used to offer "process" per batch. */
export function usePendingDeposits(enabled: boolean, watch = false) {
  const { user } = useUser()
  return useQuery({
    queryKey: [user, 'deposits', 'pending'],
    queryFn: ({ signal }) => apiFetch<DepositList>(listPath({ status: 'PENDING' }), { user, signal }),
    enabled,
    refetchInterval: watch ? POLL_MS : false,
  })
}

export function isInFlight(d: DepositDetail | undefined): boolean {
  return !!d && (d.status === 'PROCESSING' || d.attempts.some((a) => a.status === 'QUEUED' || a.status === 'RUNNING'))
}

export function useDeposit(depositId: string) {
  const { user } = useUser()
  return useQuery({
    queryKey: [user, 'deposits', 'detail', depositId],
    queryFn: ({ signal }) => apiFetch<DepositDetail>(`/deposits/${encodeURIComponent(depositId)}`, { user, signal }),
    refetchInterval: (query) => (isInFlight(query.state.data) ? POLL_MS : false),
  })
}

/** `enabled`: only once the deposit itself loaded (avoids a second 404 for hidden deposits). */
export function useHistory(depositId: string, live: boolean, enabled: boolean) {
  const { user } = useUser()
  return useQuery({
    queryKey: [user, 'deposits', 'history', depositId],
    queryFn: ({ signal }) =>
      apiFetch<HistoryEntry[]>(`/deposits/${encodeURIComponent(depositId)}/history`, { user, signal }),
    enabled,
    refetchInterval: live ? POLL_MS : false,
  })
}

export function useProcessBatch() {
  const { user } = useUser()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (batchId: string) =>
      apiFetch<ProcessQueued>(`/imports/${batchId}/process`, { user, method: 'POST' }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: [user, 'deposits'] }),
  })
}

export function useRetry() {
  const { user } = useUser()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (depositId: string) =>
      apiFetch<RetryQueued>(`/deposits/${encodeURIComponent(depositId)}/retry`, { user, method: 'POST' }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: [user, 'deposits'] }),
  })
}

/** Group pending deposits by the batch they were imported in. */
export function groupByBatch(deposits: Deposit[]): { batchId: string; deposits: Deposit[] }[] {
  const groups = new Map<string, Deposit[]>()
  for (const d of deposits) {
    groups.set(d.batch_id, [...(groups.get(d.batch_id) ?? []), d])
  }
  return [...groups.entries()].map(([batchId, items]) => ({ batchId, deposits: items }))
}
