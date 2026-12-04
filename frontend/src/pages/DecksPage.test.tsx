import { describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api, ApiError } from '../api'
import { deckSummaryFixture } from '../test/testData'
import { renderWithProviders } from '../test/render'
import DecksPage from './DecksPage'

const needsReviewDeck = {
  ...deckSummaryFixture,
  deck_id: 'DECK-20261204-070000-ABC123',
  title: 'The Water Cycle',
  subject: 'Geography',
  source: 'water_cycle.json',
  quality_status: 'needs_attention' as const,
  card_count: 4,
  review_summary: {
    pending: 2,
    approved: 1,
    rejected: 1,
    overrides: 1,
  },
}

describe('DecksPage', () => {
  it('lists saved decks with quality and review summaries', async () => {
    vi.spyOn(api, 'decks').mockResolvedValue({
      count: 2,
      decks: [deckSummaryFixture, needsReviewDeck],
    })

    renderWithProviders(<DecksPage />)

    expect(
      await screen.findByRole('heading', { name: 'Ancient Egypt' }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('heading', { name: 'The Water Cycle' }),
    ).toBeInTheDocument()
    expect(screen.getAllByText('Grounding pass').length).toBeGreaterThan(0)
    expect(screen.getAllByText('Needs review').length).toBeGreaterThan(0)
    expect(screen.getAllByText(/1 approved/)).toHaveLength(2)
  })

  it('searches by title and filters by quality', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'decks').mockResolvedValue({
      count: 2,
      decks: [deckSummaryFixture, needsReviewDeck],
    })

    renderWithProviders(<DecksPage />)
    await screen.findByRole('heading', { name: 'Ancient Egypt' })

    await user.type(screen.getByLabelText('Search saved decks'), 'water')
    expect(screen.queryByText('Ancient Egypt')).not.toBeInTheDocument()
    expect(
      screen.getByRole('heading', { name: 'The Water Cycle' }),
    ).toBeInTheDocument()

    await user.clear(screen.getByLabelText('Search saved decks'))
    await user.click(screen.getByRole('button', { name: /Needs review/i }))
    expect(screen.queryByText('Ancient Egypt')).not.toBeInTheDocument()
    expect(
      screen.getByRole('heading', { name: 'The Water Cycle' }),
    ).toBeInTheDocument()
  })

  it('shows an empty workshop prompt when no decks exist', async () => {
    vi.spyOn(api, 'decks').mockResolvedValue({ count: 0, decks: [] })

    renderWithProviders(<DecksPage />)

    expect(await screen.findByText('No decks forged yet')).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: /Open the workshop/i }),
    ).toHaveAttribute('href', '/')
  })

  it('shows a retryable error when the library cannot be read', async () => {
    vi.spyOn(api, 'decks').mockRejectedValue(
      new ApiError({
        type: 'network_error',
        message: 'Could not reach the Lesson Foundry service.',
      }),
    )

    renderWithProviders(<DecksPage />)

    expect(
      await screen.findByText('Saved decks could not be loaded'),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Try again/i })).toBeInTheDocument()
  })
})
