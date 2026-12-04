import { describe, expect, it, vi } from 'vitest'
import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api, ApiError } from '../api'
import {
  lessonFixture,
  metaFixture,
  savedDeckFixture,
  validationFixture,
} from '../test/testData'
import { renderWithProviders } from '../test/render'
import WorkspacePage from './WorkspacePage'

async function ready() {
  await screen.findByRole('button', { name: /Load sample: Ancient Egypt/ })
}

describe('WorkspacePage', () => {
  it('shows workshop facts and the synthetic lesson library', async () => {
    vi.spyOn(api, 'meta').mockResolvedValue(metaFixture)

    renderWithProviders(<WorkspacePage />)
    await ready()

    expect(
      screen.getByRole('heading', {
        name: /Forge a deck that can prove every answer/i,
      }),
    ).toBeInTheDocument()
    expect(screen.getAllByText('Saved decks').length).toBeGreaterThan(0)
    expect(screen.getByText('Sample lessons')).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: /Load sample: Photosynthesis/ }),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Lesson text')).toHaveValue('')
    expect(
      screen.getByText(/Failure logs record rule names/i),
    ).toBeInTheDocument()
  })

  it('loads a synthetic sample into the composer', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'meta').mockResolvedValue(metaFixture)
    const lesson = vi.spyOn(api, 'lesson').mockResolvedValue(lessonFixture)

    renderWithProviders(<WorkspacePage />)
    await ready()

    await user.click(
      screen.getByRole('button', { name: /Load sample: Ancient Egypt/ }),
    )

    expect(lesson).toHaveBeenCalledWith('ancient_egypt')
    await waitFor(() =>
      expect(screen.getByLabelText('Lesson text')).toHaveValue(
        lessonFixture.text,
      ),
    )
    expect(screen.getByLabelText('Source label')).toHaveValue(
      'ancient_egypt.txt',
    )
    expect(screen.getByLabelText('Title (optional)')).toHaveValue(
      'Ancient Egypt',
    )
    expect(
      await screen.findByText(/Loaded "Ancient Egypt"/),
    ).toBeInTheDocument()
  })

  it('checks a lesson and shows its pages before forging', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'meta').mockResolvedValue(metaFixture)
    vi.spyOn(api, 'lesson').mockResolvedValue(lessonFixture)
    const validate = vi.spyOn(api, 'validate').mockResolvedValue(validationFixture)

    renderWithProviders(<WorkspacePage />)
    await ready()
    await user.click(
      screen.getByRole('button', { name: /Load sample: Ancient Egypt/ }),
    )
    await waitFor(() =>
      expect(screen.getByLabelText('Lesson text')).toHaveValue(
        lessonFixture.text,
      ),
    )

    await user.click(screen.getByRole('button', { name: /Check lesson/i }))

    expect(await screen.findByText('Ready to forge')).toBeInTheDocument()
    expect(screen.getByText('Page 1')).toBeInTheDocument()
    expect(validate).toHaveBeenCalledWith(
      expect.objectContaining({
        text: lessonFixture.text,
        source: 'ancient_egypt.txt',
        title: 'Ancient Egypt',
        subject: 'History',
        format: 'text',
      }),
    )
  })

  it('rejects an empty lesson before calling the service', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'meta').mockResolvedValue(metaFixture)
    const generate = vi.spyOn(api, 'generate')

    renderWithProviders(<WorkspacePage />)
    await ready()

    await user.click(screen.getByRole('button', { name: /Forge deck/i }))
    expect(
      screen.getByText('Paste a lesson, choose a file, or load a sample first.'),
    ).toBeInTheDocument()

    await user.type(screen.getByLabelText('Lesson text'), 'Too short.')
    await user.click(screen.getByRole('button', { name: /Forge deck/i }))
    expect(screen.getByText(/Add at least 100 characters/i)).toBeInTheDocument()
    expect(generate).not.toHaveBeenCalled()
  })

  it('forges a deck from a loaded sample', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'meta').mockResolvedValue(metaFixture)
    vi.spyOn(api, 'lesson').mockResolvedValue(lessonFixture)
    const generate = vi.spyOn(api, 'generate').mockResolvedValue(savedDeckFixture)

    renderWithProviders(<WorkspacePage />)
    await ready()
    await user.click(
      screen.getByRole('button', { name: /Load sample: Ancient Egypt/ }),
    )
    await waitFor(() =>
      expect(screen.getByLabelText('Lesson text')).toHaveValue(
        lessonFixture.text,
      ),
    )

    await user.click(screen.getByRole('button', { name: /Forge deck/i }))

    expect(await screen.findByText('Deck forged')).toBeInTheDocument()
    expect(generate).toHaveBeenCalledWith(
      expect.objectContaining({
        text: lessonFixture.text,
        source: 'ancient_egypt.txt',
        title: 'Ancient Egypt',
        subject: 'History',
        format: 'text',
      }),
    )
  })

  it('reads an uploaded lesson file into the composer', async () => {
    const user = userEvent.setup()
    vi.spyOn(api, 'meta').mockResolvedValue(metaFixture)

    renderWithProviders(<WorkspacePage />)
    await ready()

    const file = new File(
      [
        'The water cycle\n--- Page 1 ---\nEvaporation changes liquid water into water vapour.',
      ],
      'water-cycle.txt',
      { type: 'text/plain' },
    )
    const input = document.querySelector<HTMLInputElement>('#lesson-file')
    expect(input).not.toBeNull()
    await user.upload(input!, file)

    await waitFor(() =>
      expect(screen.getByLabelText('Lesson text')).toHaveValue(
        'The water cycle\n--- Page 1 ---\nEvaporation changes liquid water into water vapour.',
      ),
    )
    expect(screen.getByLabelText('Source label')).toHaveValue('water-cycle.txt')
  })

  it('shows a retryable error when the configuration is unavailable', async () => {
    vi.spyOn(api, 'meta').mockRejectedValue(
      new ApiError({
        type: 'network_error',
        message: 'Could not reach the Lesson Foundry service.',
      }),
    )

    renderWithProviders(<WorkspacePage />)

    expect(
      await screen.findByText('The workshop could not load'),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Try again/i })).toBeInTheDocument()
  })
})
