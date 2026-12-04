import type {
  ApiErrorShape,
  Deck,
  DeckSummary,
  ExportPayload,
  FailureRecord,
  GenerateRequest,
  HealthResponse,
  LessonDetail,
  LessonSummary,
  Meta,
  ReviewRequest,
  ReviewResponse,
  SavedDeck,
  ValidationReport,
} from './types'

const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? ''

export class ApiError extends Error {
  type: string
  status: number
  field?: string

  constructor(payload: ApiErrorShape['error'], status = 0) {
    super(payload.message)
    this.name = 'ApiError'
    this.type = payload.type
    this.status = status
    this.field = payload.field
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: {
        Accept: 'application/json',
        'X-Original-Path': path,
        ...(init?.headers ?? {}),
      },
    })
  } catch {
    throw new ApiError(
      {
        type: 'network_error',
        message:
          'Could not reach the Lesson Foundry service. Start it with "python app.py serve-ui", then reload this page.',
      },
      0,
    )
  }

  const text = await response.text()
  let payload: unknown = null
  if (text) {
    try {
      payload = JSON.parse(text)
    } catch {
      payload = null
    }
  }

  if (!response.ok) {
    const errorPayload = (payload as ApiErrorShape | null)?.error
    throw new ApiError(
      errorPayload ?? {
        type: 'request_failed',
        message: `The service returned status ${response.status}.`,
      },
      response.status,
    )
  }

  return payload as T
}

function jsonBody(payload: unknown): RequestInit {
  return {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  }
}

export const api = {
  health: (signal?: AbortSignal) =>
    request<HealthResponse>('/api/health', { signal }),

  meta: (signal?: AbortSignal) => request<Meta>('/api/meta', { signal }),

  lessons: (signal?: AbortSignal) =>
    request<{ count: number; lessons: LessonSummary[] }>('/api/lessons', {
      signal,
    }),

  lesson: (lessonId: string, signal?: AbortSignal) =>
    request<LessonDetail>(`/api/lessons/${encodeURIComponent(lessonId)}`, {
      signal,
    }),

  decks: (limit = 50, signal?: AbortSignal) =>
    request<{ count: number; decks: DeckSummary[] }>(
      `/api/decks?limit=${limit}`,
      { signal },
    ),

  deck: (deckId: string, signal?: AbortSignal) =>
    request<Deck>(`/api/decks/${encodeURIComponent(deckId)}`, { signal }),

  failures: (limit = 100, signal?: AbortSignal) =>
    request<{ count: number; records: FailureRecord[] }>(
      `/api/failures?limit=${limit}`,
      { signal },
    ),

  validate: (payload: GenerateRequest, signal?: AbortSignal) =>
    request<ValidationReport>('/api/validate', {
      ...jsonBody(payload),
      signal,
    }),

  generate: (payload: GenerateRequest, signal?: AbortSignal) =>
    request<SavedDeck>('/api/decks', { ...jsonBody(payload), signal }),

  review: (
    deckId: string,
    payload: ReviewRequest,
    signal?: AbortSignal,
  ) =>
    request<ReviewResponse>(
      `/api/decks/${encodeURIComponent(deckId)}/review`,
      { ...jsonBody(payload), signal },
    ),

  exportDeck: (
    deckId: string,
    options: {
      format: 'csv' | 'md' | 'json'
      status: 'approved' | 'all' | 'pending' | 'rejected'
      includeOverrides: boolean
    },
    signal?: AbortSignal,
  ) => {
    const params = new URLSearchParams({
      format: options.format,
      status: options.status,
      include_overrides: options.includeOverrides ? '1' : '0',
    })
    return request<ExportPayload>(
      `/api/decks/${encodeURIComponent(deckId)}/export?${params.toString()}`,
      { signal },
    )
  },
}
