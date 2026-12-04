import { describe, expect, it } from 'vitest'
import { screen } from '@testing-library/react'
import { renderWithProviders } from '../test/render'
import NotFound from './NotFound'

describe('NotFound', () => {
  it('offers routes back into the workshop', () => {
    renderWithProviders(<NotFound />, { route: '/missing' })

    expect(
      screen.getByRole('heading', {
        name: 'That page is not in the workshop.',
      }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: /Back to the workshop/i }),
    ).toHaveAttribute('href', '/')
    expect(screen.getByRole('link', { name: 'Saved decks' })).toHaveAttribute(
      'href',
      '/decks',
    )
  })
})
