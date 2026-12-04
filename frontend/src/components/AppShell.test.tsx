import { describe, expect, it, vi } from 'vitest'
import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api, ApiError } from '../api'
import { healthFixture } from '../test/testData'
import { renderWithProviders } from '../test/render'
import { AppShell } from './AppShell'

describe('AppShell', () => {
  it('renders the brand, navigation and connected service state', async () => {
    vi.spyOn(api, 'health').mockResolvedValue(healthFixture)

    renderWithProviders(
      <AppShell>
        <p>Workshop content</p>
      </AppShell>,
      { route: '/decks' },
    )

    expect(screen.getByText('Workshop content')).toBeInTheDocument()
    expect(
      screen.getByRole('link', {
        name: /Lesson Foundry Grounded flashcard workshop/i,
      }),
    ).toHaveAttribute('href', '/')
    expect(
      screen.getAllByRole('link', { name: 'Saved decks' })[0],
    ).toHaveAttribute('href', '/decks')
    expect(
      screen.getAllByRole('link', { name: 'Failure log' })[0],
    ).toHaveAttribute('href', '/failures')
    expect(await screen.findByText('Service connected')).toBeInTheDocument()
    expect(document.title).toBe('Saved decks · Lesson Foundry')
  })

  it('opens and closes the mobile navigation', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'health').mockResolvedValue(healthFixture)

    renderWithProviders(
      <AppShell>
        <p>Workshop content</p>
      </AppShell>,
    )

    await user.click(screen.getByRole('button', { name: 'Open menu' }))
    const dialog = screen.getByRole('dialog', { name: 'Main navigation' })
    expect(dialog).toBeInTheDocument()
    expect(document.body.style.overflow).toBe('hidden')
    expect(
      within(dialog).getByRole('link', { name: 'How it works' }),
    ).toHaveAttribute('href', '/how-it-works')

    await user.click(within(dialog).getByRole('button', { name: 'Close menu' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(document.body.style.overflow).toBe('')
  })

  it('closes the mobile navigation with Escape and restores focus', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'health').mockResolvedValue(healthFixture)

    renderWithProviders(
      <AppShell>
        <p>Workshop content</p>
      </AppShell>,
    )

    const openButton = screen.getByRole('button', { name: 'Open menu' })
    await user.click(openButton)
    await user.keyboard('{Escape}')

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(openButton).toHaveFocus()
  })

  it('reports an offline service without blocking the page', async () => {
    vi.spyOn(api, 'health').mockRejectedValue(
      new ApiError({
        type: 'network_error',
        message: 'Could not reach the Lesson Foundry service.',
      }),
    )

    renderWithProviders(
      <AppShell>
        <p>Workshop content</p>
      </AppShell>,
    )

    expect(await screen.findByText('Service offline')).toBeInTheDocument()
    expect(screen.getByText('Workshop content')).toBeInTheDocument()
    expect(
      screen.getByTitle('Could not reach the Lesson Foundry service.'),
    ).toHaveTextContent('Service offline')
  })
})
