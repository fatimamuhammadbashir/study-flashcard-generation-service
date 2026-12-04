import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  CalendarDays,
  FileText,
  FolderOpen,
  Hammer,
  Search,
  ShieldCheck,
} from 'lucide-react'
import { PageHeader } from '../components/PageHeader'
import { Pill } from '../components/Pill'
import { EmptyState, ErrorState, LoadingState } from '../components/States'
import { useDecks } from '../hooks/useApiResources'
import type { QualityStatus } from '../types'
import { formatDate, pluralise, qualityLabel, qualityTone } from '../utils'

type QualityFilter = 'all' | QualityStatus

export default function DecksPage() {
  const decks = useDecks()
  const [query, setQuery] = useState('')
  const [quality, setQuality] = useState<QualityFilter>('all')

  const visible = useMemo(() => {
    if (!decks.data) return []
    const needle = query.trim().toLowerCase()
    return decks.data.decks.filter((deck) => {
      if (quality !== 'all' && deck.quality_status !== quality) return false
      if (!needle) return true
      return [deck.deck_id, deck.title, deck.subject, deck.source]
        .join(' ')
        .toLowerCase()
        .includes(needle)
    })
  }, [decks.data, query, quality])

  return (
    <>
      <PageHeader
        eyebrow="Deck library"
        title="Saved decks, ready for review."
        description="Every deck keeps its lesson snapshot, cited pages, review trail and quality checks. Open a deck to approve, reject or edit individual cards."
        action={
          <Link to="/" className="button button-primary">
            <Hammer size={16} />
            Forge a deck
          </Link>
        }
      />

      {decks.data ? (
        <div className="library-toolbar">
          <div className="search-field">
            <Search size={16} aria-hidden="true" />
            <label htmlFor="deck-search" className="visually-hidden">
              Search saved decks
            </label>
            <input
              id="deck-search"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search title, subject, source or deck ID"
            />
          </div>
          <div className="segmented" role="group" aria-label="Filter by quality">
            {(
              [
                ['all', 'All decks'],
                ['pass', 'Grounding pass'],
                ['needs_attention', 'Needs review'],
              ] as Array<[QualityFilter, string]>
            ).map(([value, label]) => (
              <button
                key={value}
                type="button"
                className={`segment ${quality === value ? 'active' : ''}`}
                aria-pressed={quality === value}
                onClick={() => setQuality(value)}
              >
                {label}
              </button>
            ))}
          </div>
          <span className="result-count">
            {visible.length} of {decks.data.count}
          </span>
        </div>
      ) : null}

      {decks.loading ? (
        <section className="panel">
          <LoadingState label="Loading saved decks" rows={4} />
        </section>
      ) : decks.error ? (
        <ErrorState
          title="Saved decks could not be loaded"
          message={decks.error}
          onRetry={decks.reload}
        />
      ) : decks.data && decks.data.count === 0 ? (
        <EmptyState
          icon={<FolderOpen size={22} />}
          title="No decks forged yet"
          message="Start with a lesson from the library, check its pages, then generate your first deck."
          action={
            <Link to="/" className="button button-primary">
              <Hammer size={16} />
              Open the workshop
            </Link>
          }
        />
      ) : visible.length === 0 ? (
        <EmptyState
          icon={<Search size={22} />}
          title="No decks match those filters"
          message="Try a different search term, or clear the quality filter."
          action={
            <button
              type="button"
              className="button button-secondary"
              onClick={() => {
                setQuery('')
                setQuality('all')
              }}
            >
              Clear filters
            </button>
          }
        />
      ) : (
        <div className="deck-grid">
          {visible.map((deck) => {
            const review = deck.review_summary
            const total = Math.max(deck.card_count, 1)
            return (
              <Link
                key={deck.deck_id}
                to={`/decks/${deck.deck_id}`}
                className="deck-card"
              >
                <div className="deck-card-head">
                  <Pill tone={qualityTone(deck.quality_status)}>
                    <ShieldCheck size={12} aria-hidden="true" />
                    {qualityLabel(deck.quality_status)}
                  </Pill>
                  <span className="deck-subject">{deck.subject}</span>
                </div>
                <h2>{deck.title}</h2>
                <p className="deck-source">
                  <FileText size={14} aria-hidden="true" />
                  {deck.source}
                </p>
                <div className="deck-meta">
                  <span>
                    {pluralise(deck.card_count, 'card')} ·{' '}
                    {pluralise(deck.page_count, 'page')}
                  </span>
                  <span>
                    <CalendarDays size={13} aria-hidden="true" />
                    {formatDate(deck.created_at)}
                  </span>
                </div>
                <div
                  className="review-bar"
                  aria-label={`${review.approved} approved, ${review.pending} pending, ${review.rejected} rejected`}
                >
                  <span
                    className="review-approved"
                    style={{ width: `${(review.approved / total) * 100}%` }}
                  />
                  <span
                    className="review-pending"
                    style={{ width: `${(review.pending / total) * 100}%` }}
                  />
                  <span
                    className="review-rejected"
                    style={{ width: `${(review.rejected / total) * 100}%` }}
                  />
                </div>
                <div className="deck-card-foot">
                  <span className="review-counts">
                    {review.approved} approved · {review.pending} pending
                    {review.overrides > 0
                      ? ` · ${pluralise(review.overrides, 'override')}`
                      : ''}
                  </span>
                  <span className="open-deck">
                    Open deck <ArrowRight size={14} aria-hidden="true" />
                  </span>
                </div>
              </Link>
            )
          })}
        </div>
      )}
    </>
  )
}
