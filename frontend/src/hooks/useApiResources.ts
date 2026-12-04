import { useCallback, useEffect, useState } from 'react'
import { api, ApiError } from '../api'
import type {
  Deck,
  DeckSummary,
  FailureRecord,
  HealthResponse,
  Meta,
} from '../types'

function messageFor(error: unknown): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error) return error.message
  return 'The Lesson Foundry service could not complete the request.'
}

export interface Resource<T> {
  data: T | null
  loading: boolean
  error: string | null
  reload: () => void
}

function useResource<T>(
  loader: (signal: AbortSignal) => Promise<T>,
  deps: unknown[],
): Resource<T> {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reloadToken, setReloadToken] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    let active = true
    setLoading(true)
    setError(null)
    loader(controller.signal)
      .then((payload) => {
        if (!active) return
        setData(payload)
      })
      .catch((cause: unknown) => {
        if (!active || controller.signal.aborted) return
        setError(messageFor(cause))
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
      controller.abort()
    }
    // The caller owns the dependency list for this small service API.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, reloadToken])

  const reload = useCallback(() => setReloadToken((value) => value + 1), [])
  return { data, loading, error, reload }
}

export function useHealth(): Resource<HealthResponse> {
  return useResource<HealthResponse>((signal) => api.health(signal), [])
}

export function useMeta(): Resource<Meta> {
  return useResource<Meta>((signal) => api.meta(signal), [])
}

export function useDecks(limit = 50): Resource<{
  count: number
  decks: DeckSummary[]
}> {
  return useResource((signal) => api.decks(limit, signal), [limit])
}

export function useDeck(deckId: string): Resource<Deck> {
  return useResource((signal) => api.deck(deckId, signal), [deckId])
}

export function useFailures(limit = 100): Resource<{
  count: number
  records: FailureRecord[]
}> {
  return useResource((signal) => api.failures(limit, signal), [limit])
}
