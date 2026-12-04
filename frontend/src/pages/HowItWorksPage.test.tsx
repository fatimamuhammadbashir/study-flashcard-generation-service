import { describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import { api } from '../api'
import { metaFixture } from '../test/testData'
import { renderWithProviders } from '../test/render'
import HowItWorksPage from './HowItWorksPage'

describe('HowItWorksPage', () => {
  it('explains the deterministic pipeline and configured limits', async () => {
    vi.spyOn(api, 'meta').mockResolvedValue(metaFixture)

    renderWithProviders(<HowItWorksPage />)

    expect(
      screen.getByRole('heading', { name: 'Rules in, cited cards out.' }),
    ).toBeInTheDocument()
    expect(
      await screen.findByText('100–50,000 characters'),
    ).toBeInTheDocument()
    expect(screen.getByText(/82\s*%/)).toBeInTheDocument()
    expect(
      screen.getByRole('heading', {
        name: 'Four sentence rules propose the cards',
      }),
    ).toBeInTheDocument()
    expect(
      screen.getByText(/No hidden model, no invented facts/i),
    ).toBeInTheDocument()
    expect(
      screen.getByText(/Default export contains approved, grounded cards only/i),
    ).toBeInTheDocument()
  })

  it('still explains the safeguards without configuration data', async () => {
    vi.spyOn(api, 'meta').mockRejectedValue(new Error('service offline'))

    renderWithProviders(<HowItWorksPage />)

    expect(
      screen.getByRole('heading', { name: 'Rules in, cited cards out.' }),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Every answer must survive the checklist'),
    ).toBeInTheDocument()
    expect(
      screen.getByText(/excludes lesson text, source excerpts and full answers/i),
    ).toBeInTheDocument()
  })
})
