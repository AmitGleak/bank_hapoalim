import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { apiFetch, type Schemas } from '../api/client'
import { useUser } from '../users/UserContext'

export type ImportBatchItem = Schemas['ImportBatchItem']
export type ImportSummary = Schemas['ImportSummary']
export type ImportAccepted = Schemas['ImportAccepted']

export const MAX_UPLOAD_BYTES = 5 * 1024 * 1024 // same limit as the backend

export function useImports(enabled: boolean) {
  const { user } = useUser()
  return useQuery({
    queryKey: [user, 'imports'],
    queryFn: ({ signal }) => apiFetch<ImportBatchItem[]>('/imports', { user, signal }),
    enabled,
  })
}

/** Batch summary; polls every second until the consumer has handled every row. */
export function useImport(batchId: string) {
  const { user } = useUser()
  return useQuery({
    queryKey: [user, 'imports', batchId],
    queryFn: ({ signal }) => apiFetch<ImportSummary>(`/imports/${batchId}`, { user, signal }),
    refetchInterval: (query) => (query.state.data && !query.state.data.complete ? 1000 : false),
  })
}

export function useUpload() {
  const { user } = useUser()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (file: File) => {
      const form = new FormData()
      form.append('file', file)
      return apiFetch<ImportAccepted>('/imports', { user, method: 'POST', body: form })
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [user, 'imports'] })
      queryClient.invalidateQueries({ queryKey: [user, 'deposits'] })
    },
  })
}

/** Client-side pre-check; the server validates again. Returns an error message or null. */
export function checkUploadFile(file: File): string | null {
  if (!file.name.toLowerCase().endsWith('.xlsx')) return 'Please choose an Excel .xlsx file.'
  if (file.size > MAX_UPLOAD_BYTES) return 'The file is larger than 5 MB.'
  if (file.size === 0) return 'The file is empty.'
  return null
}
