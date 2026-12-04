import { describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api, ApiError } from '../api'
import { deckFixture, failuresFixture } from '../test/testData'
import { renderWithProviders } from '../test/render'
import FailuresPage from './FailuresPage'

describe('FailuresPage', () => {
  it('shows the privacy guarantee and logged events', async () => {
    vi.spyOn(api, 'failures').mockResolvedValue({
      count: 3,
      records: failuresFixture,
    })

    renderWithProviders(<FailuresPage />)

    expect(await screen.findByText('Candidate rejected')).toBeInTheDocument()
    expect(
      screen.getByText(/Lesson text, source excerpts and full answers are never written/i),
    ).toBeInTheDocument()
    expect(screen.getByText('Duplicate skipped')).toBeInTheDocument()
    expect(screen.getByText('Unsupported edit')).toBeInTheDocument()
    expect(screen.getByText('Answer is too generic.')).toBeInTheDocument()
    expect(screen.getByText(/94% similar to FC-001/)).toBeInTheDocument()
    expect(
      screen.getAllByRole('link', { name: new RegExp(deckFixture.deck_id) }),
    ).toHaveLength(3)
  })

  it('filters the log by event type', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'failures').mockResolvedValue({
      count: 3,
      records: failuresFixture,
    })

    renderWithProviders(<FailuresPage />)
    await screen.findByText('Candidate rejected')

    await user.click(screen.getByRole('button', { name: /^Duplicates/ }))
    expect(screen.getByText('Duplicate skipped')).toBeInTheDocument()
    expect(screen.queryByText('Candidate rejected')).not.toBeInTheDocument()
    expect(screen.queryByText('Unsupported edit')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Unsupported edits/ }))
    expect(screen.getByText('Unsupported edit')).toBeInTheDocument()
    expect(screen.getByText(/The edit was not saved/)).toBeInTheDocument()
  })

  it('shows an empty state when nothing has been logged', async () => {
    vi.spyOn(api, 'failures').mockResolvedValue({ count: 0, records: [] })

    renderWithProviders(<FailuresPage />)

    expect(await screen.findByText('No edge cases logged')).toBeInTheDocument()
  })

  it('shows a retryable error when the log cannot be read', async () => {
    vi.spyOn(api, 'failures').mockRejectedValue(
      new ApiError({
        type: 'network_error',
        message: 'Could not reach the Lesson Foundry service.',
      }),
    )

    renderWithProviders(<FailuresPage />)

    expect(
      await screen.findByText('The failure log could not be read'),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Try again/i })).toBeInTheDocument()
  })
})
