import { useMutation } from '@tanstack/react-query'

import { apiFetch, type Schemas } from '../api/client'
import { useUser } from '../users/UserContext'

export type AskRequest = Schemas['AskRequest']
export type AskResponse = Schemas['AskResponse']
export type Citation = Schemas['CitationOut']
export type TraceEntry = Schemas['TraceEntryOut']

export function useAsk() {
  const { user } = useUser()
  return useMutation({
    mutationFn: (body: AskRequest) => apiFetch<AskResponse>('/assistant/ask', { user, method: 'POST', body }),
  })
}
