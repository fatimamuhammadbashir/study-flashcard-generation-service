import { describe, expect, it, vi } from 'vitest'
import { api, ApiError } from './api'
import {
  deckFixture,
  savedDeckFixture,
  validationFixture,
} from './test/testData'

function response(body: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    text: async () => JSON.stringify(body),
  } as Response
}

describe('API client', () => {
  it('posts lesson text to the generate endpoint', async () => {
    const fetchMock = vi.fn().mockResolvedValue(response(savedDeckFixture, 201))
    vi.stubGlobal('fetch', fetchMock)

    const result = await api.generate({
      text: 'A lesson long enough to pass validation.',
      source: 'lesson.txt',
      format: 'text',
      title: 'A lesson',
      subject: 'Science',
    })

    expect(result.deck.deck_id).toBe(deckFixture.deck_id)
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/decks')
    expect(init.method).toBe('POST')
    expect(init.headers).toMatchObject({ 'Content-Type': 'application/json' })
    expect(JSON.parse(String(init.body))).toMatchObject({
      source: 'lesson.txt',
      format: 'text',
      subject: 'Science',
    })
  })

  it('validates a lesson through the check endpoint', async () => {
    const fetchMock = vi.fn().mockResolvedValue(response(validationFixture))
    vi.stubGlobal('fetch', fetchMock)

    const report = await api.validate({
      text: 'A lesson',
      source: 'lesson.txt',
      format: 'text',
    })

    expect(report.page_count).toBe(2)
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/validate',
      expect.objectContaining({ method: 'POST' }),
    )
  })

  it('encodes a deck id and sends review fields', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      response({
        card: deckFixture.cards[1],
        deck_id: deckFixture.deck_id,
        review_summary: deckFixture.review_summary,
        quality_status: 'pass',
        quality_checks: deckFixture.quality_checks,
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await api.review('DECK 1/unsafe', {
      action: 'edit',
      card_id: 'FC-002',
      question: 'New question?',
      answer: 'An answer',
      actor: 'Teacher',
      allow_unsupported: true,
    })

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit]
    expect(url).toBe('/api/decks/DECK%201%2Funsafe/review')
    expect(JSON.parse(String(init.body))).toMatchObject({
      action: 'edit',
      card_id: 'FC-002',
      allow_unsupported: true,
    })
  })

  it('builds export query parameters', async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      response({
        deck_id: deckFixture.deck_id,
        filename: 'deck.csv',
        media_type: 'text/csv',
        content: 'card_id,question',
        card_count: 1,
        status: 'approved',
        include_overrides: false,
        quality_status: 'pass',
        review_summary: deckFixture.review_summary,
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    await api.exportDeck(deckFixture.deck_id, {
      format: 'csv',
      status: 'approved',
      includeOverrides: false,
    })

    expect(fetchMock.mock.calls[0][0]).toBe(
      `/api/decks/${deckFixture.deck_id}/export?format=csv&status=approved&include_overrides=0`,
    )
  })

  it('surfaces a structured API error', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        response(
          {
            error: {
              type: 'validation_error',
              message: 'Lesson is too short.',
              field: 'text',
            },
          },
          400,
        ),
      ),
    )

    await expect(
      api.generate({ text: 'Too short.', source: 'x.txt', format: 'text' }),
    ).rejects.toMatchObject({
      name: 'ApiError',
      type: 'validation_error',
      status: 400,
      field: 'text',
      message: 'Lesson is too short.',
    })
  })

  it('turns a network failure into a helpful service error', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('failed')))

    const failure = api.health()
    await expect(failure).rejects.toBeInstanceOf(ApiError)
    await expect(api.health()).rejects.toThrow(/serve-ui/)
  })

  it('throws a plain error for a non-JSON response', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 502,
        text: async () => '<html>bad gateway</html>',
      } as Response),
    )

    await expect(api.decks()).rejects.toThrow(
      'The service returned status 502.',
    )
  })
})
