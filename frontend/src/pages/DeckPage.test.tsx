import { describe, expect, it, vi } from 'vitest'
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router-dom'
import { api, ApiError } from '../api'
import { cardFixture, deckFixture } from '../test/testData'
import { renderWithProviders } from '../test/render'
import DeckPage from './DeckPage'

function renderDeck(deckId = deckFixture.deck_id) {
  return renderWithProviders(
    <Routes>
      <Route path="/decks/:deckId" element={<DeckPage />} />
    </Routes>,
    { route: `/decks/${deckId}` },
  )
}

function cardRegion(question: RegExp) {
  return screen.getByRole('article', { name: question })
}

async function approveSecondCard(user: ReturnType<typeof userEvent.setup>) {
  const card = cardRegion(/When did the Battle of the Nile/)
  await user.click(within(card).getByRole('button', { name: 'Approve' }))
}

describe('DeckPage', () => {
  it('loads a deck with its quality checks, cards and ledger', async () => {
    const deck = vi.spyOn(api, 'deck').mockResolvedValue(deckFixture)

    renderDeck()

    expect(
      await screen.findByRole('heading', { name: 'Ancient Egypt' }),
    ).toBeInTheDocument()
    expect(deck).toHaveBeenCalledWith(
      deckFixture.deck_id,
      expect.any(AbortSignal),
    )
    expect(screen.getByText('All checks passed')).toBeInTheDocument()
    expect(
      screen.getByRole('heading', {
        name: 'When did the Battle of the Nile take place?',
      }),
    ).toBeInTheDocument()
    expect(screen.getByText('Answer is too generic.')).toBeInTheDocument()
    expect(screen.getByText(/94% match/)).toBeInTheDocument()
    expect(screen.getByText('Review progress')).toBeInTheDocument()
  })

  it('filters cards by review status and searches them', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'deck').mockResolvedValue(deckFixture)

    renderDeck()
    await screen.findByRole('heading', { name: 'Ancient Egypt' })

    await user.click(screen.getByRole('button', { name: /^Rejected/ }))
    expect(
      screen.queryByRole('heading', {
        name: 'When did the Battle of the Nile take place?',
      }),
    ).not.toBeInTheDocument()
    expect(
      screen.getByRole('heading', {
        name: /Fill in the blank: Ancient/,
      }),
    ).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /^All cards/ }))
    await user.type(
      screen.getByLabelText('Search cards'),
      'Battle of the Nile',
    )
    expect(
      screen.getByRole('heading', {
        name: 'When did the Battle of the Nile take place?',
      }),
    ).toBeInTheDocument()
    expect(
      screen.queryByRole('heading', { name: 'What is the Nile?' }),
    ).not.toBeInTheDocument()
  })

  it('approves a pending card and updates the review summary', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'deck').mockResolvedValue(deckFixture)
    const approvedCard = {
      ...deckFixture.cards[1],
      status: 'approved' as const,
    }
    const review = vi.spyOn(api, 'review').mockResolvedValue({
      card: approvedCard,
      deck_id: deckFixture.deck_id,
      review_summary: {
        pending: 0,
        approved: 2,
        rejected: 1,
        overrides: 0,
      },
      quality_status: 'pass',
      quality_checks: deckFixture.quality_checks,
    })

    renderDeck()
    await screen.findByRole('heading', { name: 'Ancient Egypt' })
    await approveSecondCard(user)

    expect(review).toHaveBeenCalledWith(deckFixture.deck_id, {
      action: 'approve',
      card_id: 'FC-002',
      actor: 'Teacher',
    })
    expect(await screen.findByText('Card approved')).toBeInTheDocument()
    const card = cardRegion(/When did the Battle of the Nile/)
    await waitFor(() =>
      expect(within(card).getByText('Approved')).toBeInTheDocument(),
    )
  })

  it('refuses an unsupported edit, then saves it as an explicit override', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'deck').mockResolvedValue(deckFixture)
    const overrideCard = cardFixture({
      card_id: 'FC-002',
      question: 'What did the Battle of the Nile produce?',
      answer: 'green cheese',
      page: 2,
      override: true,
      status: 'pending',
      revision: 1,
      grounding: {
        grounded: false,
        checks: [
          {
            id: 'answer_on_page',
            passed: false,
            detail: 'Answer does not appear on the cited page.',
          },
        ],
        reasons: ['Answer does not appear on the cited page.'],
      },
    })
    const review = vi
      .spyOn(api, 'review')
      .mockRejectedValueOnce(
        new ApiError({
          type: 'grounding_error',
          message: 'The edited answer is not supported by the source page.',
        }),
      )
      .mockResolvedValueOnce({
        card: overrideCard,
        deck_id: deckFixture.deck_id,
        review_summary: {
          pending: 1,
          approved: 1,
          rejected: 1,
          overrides: 1,
        },
        quality_status: 'needs_attention',
        quality_checks: {
          ...deckFixture.quality_checks,
          all_answers_grounded: false,
        },
      })

    renderDeck()
    await screen.findByRole('heading', { name: 'Ancient Egypt' })
    const card = cardRegion(/When did the Battle of the Nile/)
    await user.click(within(card).getByRole('button', { name: 'Edit' }))
    const answer = within(card).getByLabelText('Answer')
    await user.clear(answer)
    await user.type(answer, 'green cheese')
    await user.click(within(card).getByRole('button', { name: /Save edit/i }))

    expect(
      await within(card).findByText(
        'The edited answer is not supported by the source page.',
      ),
    ).toBeInTheDocument()
    expect(
      within(card).getByRole('checkbox', {
        name: /Save as an unsupported override/i,
      }),
    ).toBeInTheDocument()

    await user.click(
      within(card).getByRole('checkbox', {
        name: /Save as an unsupported override/i,
      }),
    )
    await user.click(within(card).getByRole('button', { name: /Save edit/i }))

    await waitFor(() =>
      expect(review).toHaveBeenLastCalledWith(deckFixture.deck_id, {
        action: 'edit',
        card_id: 'FC-002',
        question: 'When did the Battle of the Nile take place?',
        answer: 'green cheese',
        actor: 'Teacher',
        note: '',
        allow_unsupported: true,
      }),
    )
    expect(await screen.findByText('Needs review')).toBeInTheDocument()
  })

  it('downloads an approved export', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'deck').mockResolvedValue(deckFixture)
    const exportDeck = vi.spyOn(api, 'exportDeck').mockResolvedValue({
      deck_id: deckFixture.deck_id,
      filename: `${deckFixture.deck_id}-approved.csv`,
      media_type: 'text/csv; charset=utf-8',
      content: 'card_id,question,answer',
      card_count: 1,
      status: 'approved',
      include_overrides: false,
      quality_status: 'pass',
      review_summary: deckFixture.review_summary,
    })
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:test-export')
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    renderDeck()
    await screen.findByRole('heading', { name: 'Ancient Egypt' })
    expect(screen.getByText('1 card in this export')).toBeInTheDocument()

    await user.click(
      screen.getByRole('button', { name: /Download export/i }),
    )

    expect(exportDeck).toHaveBeenCalledWith(deckFixture.deck_id, {
      format: 'csv',
      status: 'approved',
      includeOverrides: false,
    })
    expect(await screen.findByText(/Downloaded .*1 card/)).toBeInTheDocument()
  })

  it('shows an error for an unknown deck', async () => {
    vi.spyOn(api, 'deck').mockRejectedValue(
      new ApiError({
        type: 'storage_error',
        message: 'Saved deck not found.',
      }),
    )

    renderDeck('DECK-MISSING')

    expect(
      await screen.findByText('That deck could not be opened'),
    ).toBeInTheDocument()
    expect(screen.getByText('Saved deck not found.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Try again/i })).toBeInTheDocument()
  })
})
