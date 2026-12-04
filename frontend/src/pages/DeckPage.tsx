import { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Download,
  FileJson,
  FileSpreadsheet,
  FileText,
  History,
  Layers3,
  LoaderCircle,
  Search,
  ShieldCheck,
  XCircle,
} from 'lucide-react'
import { api, ApiError } from '../api'
import { CardReview } from '../components/CardReview'
import { PageHeader } from '../components/PageHeader'
import { Pill } from '../components/Pill'
import { EmptyState, ErrorState, LoadingState } from '../components/States'
import { useToast } from '../components/ToastProvider'
import { useDeck } from '../hooks/useApiResources'
import type {
  CardStatus,
  Deck,
  ReviewRequest,
  ReviewResponse,
} from '../types'
import {
  downloadText,
  formatDate,
  formatNumber,
  pluralise,
  qualityCheckLabels,
  qualityLabel,
  qualityTone,
  ruleLabel,
} from '../utils'

type StatusFilter = 'all' | CardStatus | 'overrides'
type ExportFormat = 'csv' | 'md' | 'json'
type ExportStatus = 'approved' | 'all' | 'pending' | 'rejected'

const filters: Array<[StatusFilter, string]> = [
  ['all', 'All cards'],
  ['pending', 'Pending'],
  ['approved', 'Approved'],
  ['rejected', 'Rejected'],
  ['overrides', 'Overrides'],
]

export default function DeckPage() {
  const { deckId = '' } = useParams()
  const resource = useDeck(deckId)
  const { pushToast } = useToast()
  const [deck, setDeck] = useState<Deck | null>(null)
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all')
  const [query, setQuery] = useState('')
  const [reviewer, setReviewer] = useState(() => {
    try {
      return localStorage.getItem('lesson-foundry-reviewer') || 'Teacher'
    } catch {
      return 'Teacher'
    }
  })
  const [exportFormat, setExportFormat] = useState<ExportFormat>('csv')
  const [exportStatus, setExportStatus] = useState<ExportStatus>('approved')
  const [includeOverrides, setIncludeOverrides] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState<string | null>(null)
  const [lastExport, setLastExport] = useState<string | null>(null)

  useEffect(() => {
    if (resource.data) setDeck(resource.data)
  }, [resource.data])

  useEffect(() => {
    try {
      localStorage.setItem('lesson-foundry-reviewer', reviewer)
    } catch {
      // Storage can be unavailable in private browsing; reviewing still works.
    }
  }, [reviewer])

  const visibleCards = useMemo(() => {
    if (!deck) return []
    const needle = query.trim().toLowerCase()
    return deck.cards.filter((card) => {
      if (statusFilter === 'overrides' && !card.override) return false
      if (
        statusFilter !== 'all' &&
        statusFilter !== 'overrides' &&
        card.status !== statusFilter
      ) {
        return false
      }
      if (!needle) return true
      return [card.card_id, card.question, card.answer, card.term, card.rule]
        .join(' ')
        .toLowerCase()
        .includes(needle)
    })
  }, [deck, query, statusFilter])

  const exportableCount = useMemo(() => {
    if (!deck) return 0
    return deck.cards.filter((card) => {
      if (exportStatus !== 'all' && card.status !== exportStatus) return false
      if (card.override) return includeOverrides
      return card.grounding.grounded
    }).length
  }, [deck, exportStatus, includeOverrides])

  async function handleReview(
    request: ReviewRequest,
  ): Promise<ApiError | null> {
    try {
      const response: ReviewResponse = await api.review(deckId, request)
      setDeck((current) =>
        current
          ? {
              ...current,
              cards: current.cards.map((card) =>
                card.card_id === response.card.card_id ? response.card : card,
              ),
              review_summary: response.review_summary,
              quality_status: response.quality_status,
              quality_checks: response.quality_checks,
            }
          : current,
      )
      pushToast(
        'success',
        request.action === 'edit'
          ? 'Card updated'
          : request.action === 'approve'
            ? 'Card approved'
            : 'Card rejected',
        `${request.card_id} · ${response.review_summary.approved} approved, ${response.review_summary.pending} pending.`,
      )
      return null
    } catch (cause) {
      if (cause instanceof ApiError) return cause
      return new ApiError({
        type: 'request_failed',
        message:
          cause instanceof Error
            ? cause.message
            : 'The review action could not be saved.',
      })
    }
  }

  async function handleExport() {
    if (!deck) return
    setExporting(true)
    setExportError(null)
    setLastExport(null)
    try {
      const payload = await api.exportDeck(deck.deck_id, {
        format: exportFormat,
        status: exportStatus,
        includeOverrides,
      })
      downloadText(payload.filename, payload.content, payload.media_type)
      setLastExport(
        `${payload.filename} · ${pluralise(payload.card_count, 'card')}`,
      )
      pushToast(
        'success',
        'Export ready',
        `${pluralise(payload.card_count, 'card')} downloaded as ${payload.filename}.`,
      )
    } catch (cause) {
      setExportError(
        cause instanceof Error ? cause.message : 'The export could not be built.',
      )
    } finally {
      setExporting(false)
    }
  }

  if (resource.loading && !deck) {
    return (
      <>
        <Link to="/decks" className="back-link">
          <ArrowLeft size={15} /> All saved decks
        </Link>
        <section className="panel">
          <LoadingState label="Opening the deck" rows={6} />
        </section>
      </>
    )
  }

  if (resource.error || !deck) {
    return (
      <>
        <Link to="/decks" className="back-link">
          <ArrowLeft size={15} /> All saved decks
        </Link>
        <ErrorState
          title="That deck could not be opened"
          message={
            resource.error ??
            'The deck was not found. It may have been removed from storage.'
          }
          onRetry={resource.reload}
        />
      </>
    )
  }

  const review = deck.review_summary
  const total = Math.max(deck.cards.length, 1)
  const filterCounts: Record<StatusFilter, number> = {
    all: deck.cards.length,
    pending: review.pending,
    approved: review.approved,
    rejected: review.rejected,
    overrides: review.overrides,
  }
  const qualityFailures = qualityCheckLabels.filter(
    (check) => !deck.quality_checks[check.key],
  )

  return (
    <>
      <Link to="/decks" className="back-link">
        <ArrowLeft size={15} /> All saved decks
      </Link>

      <PageHeader
        eyebrow={`Deck ${deck.deck_id}`}
        title={deck.lesson.title}
        description={
          <>
            {deck.lesson.subject} · {deck.lesson.source} ·{' '}
            {pluralise(deck.lesson.page_count, 'page')} · created{' '}
            {formatDate(deck.created_at)}
          </>
        }
        action={
          <div className="deck-header-pills">
            <Pill tone={qualityTone(deck.quality_status)}>
              <ShieldCheck size={13} aria-hidden="true" />
              {qualityLabel(deck.quality_status)}
            </Pill>
            <a className="button button-secondary" href="#export-panel">
              <Download size={15} /> Export
            </a>
          </div>
        }
      />

      <div className="stat-strip deck-stats" aria-label="Deck review summary">
        <div className="stat">
          <span className="stat-icon" aria-hidden="true">
            <Layers3 size={18} />
          </span>
          <span className="stat-copy">
            <span className="stat-label">Cards</span>
            <strong>{formatNumber(deck.cards.length)}</strong>
            <em>{pluralise(deck.lesson.page_count, 'source page')}</em>
          </span>
        </div>
        <div className="stat">
          <span className="stat-icon" aria-hidden="true">
            <CheckCircle2 size={18} />
          </span>
          <span className="stat-copy">
            <span className="stat-label">Approved</span>
            <strong>{formatNumber(review.approved)}</strong>
            <em>Ready for default export</em>
          </span>
        </div>
        <div className="stat">
          <span className="stat-icon" aria-hidden="true">
            <History size={18} />
          </span>
          <span className="stat-copy">
            <span className="stat-label">Pending</span>
            <strong>{formatNumber(review.pending)}</strong>
            <em>Awaiting teacher review</em>
          </span>
        </div>
        <div className="stat">
          <span className="stat-icon" aria-hidden="true">
            <XCircle size={18} />
          </span>
          <span className="stat-copy">
            <span className="stat-label">Rejected</span>
            <strong>{formatNumber(review.rejected)}</strong>
            <em>Kept in the audit trail</em>
          </span>
        </div>
        <div className="stat">
          <span className="stat-icon" aria-hidden="true">
            <AlertTriangle size={18} />
          </span>
          <span className="stat-copy">
            <span className="stat-label">Overrides</span>
            <strong>{formatNumber(review.overrides)}</strong>
            <em>Excluded from default export</em>
          </span>
        </div>
      </div>

      <div className="deck-layout">
        <div className="deck-main">
          <section className="panel quality-panel" aria-labelledby="quality-title">
            <div className="panel-head">
              <div>
                <span className="eyebrow">Quality gate</span>
                <h2 id="quality-title">Evidence checks</h2>
              </div>
              <Pill tone={qualityTone(deck.quality_status)}>
                {deck.quality_status === 'pass'
                  ? 'All checks passed'
                  : `${qualityFailures.length} ${
                      qualityFailures.length === 1 ? 'check needs' : 'checks need'
                    } attention`}
              </Pill>
            </div>
            <div className="quality-grid">
              {qualityCheckLabels.map((check) => {
                const passed = deck.quality_checks[check.key]
                return (
                  <div
                    key={check.key}
                    className={`quality-item ${passed ? 'pass' : 'fail'}`}
                  >
                    {passed ? (
                      <CheckCircle2 size={16} aria-hidden="true" />
                    ) : (
                      <AlertTriangle size={16} aria-hidden="true" />
                    )}
                    <div>
                      <strong>{check.label}</strong>
                      <p>{check.help}</p>
                    </div>
                  </div>
                )
              })}
            </div>
            {deck.quality_status === 'needs_attention' ? (
              <p className="quality-note">
                A flagged override or ungrounded card is keeping this deck out of
                the default export. Fix the evidence, or export with overrides
                explicitly included.
              </p>
            ) : null}
          </section>

          <section className="panel review-panel" aria-labelledby="review-title">
            <div className="panel-head review-panel-head">
              <div>
                <span className="eyebrow">Card review</span>
                <h2 id="review-title">Approve with the evidence in view</h2>
              </div>
              <div className="reviewer-field">
                <label htmlFor="reviewer-name">Reviewing as</label>
                <input
                  id="reviewer-name"
                  value={reviewer}
                  onChange={(event) => setReviewer(event.target.value)}
                  maxLength={80}
                  placeholder="Teacher"
                />
              </div>
            </div>

            <div className="review-toolbar">
              <div className="search-field">
                <Search size={16} aria-hidden="true" />
                <label htmlFor="card-search" className="visually-hidden">
                  Search cards
                </label>
                <input
                  id="card-search"
                  type="search"
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder="Search questions, answers or terms"
                />
              </div>
              <span className="result-count">
                {visibleCards.length} of {deck.cards.length}
              </span>
            </div>

            <div
              className="segmented filter-segments"
              role="group"
              aria-label="Filter cards by review status"
            >
              {filters.map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  className={`segment ${statusFilter === value ? 'active' : ''}`}
                  aria-pressed={statusFilter === value}
                  onClick={() => setStatusFilter(value)}
                >
                  {label}
                  <span className="segment-count">{filterCounts[value]}</span>
                </button>
              ))}
            </div>

            {deck.cards.length === 0 ? (
              <EmptyState
                title="No cards survived the checks"
                message="The generator found no grounded candidates in this lesson. Try a lesson with full sentences, definitions, dates or lists."
                action={
                  <Link to="/" className="button button-primary">
                    Forge another deck
                  </Link>
                }
              />
            ) : visibleCards.length === 0 ? (
              <EmptyState
                title="No cards match those filters"
                message="Try a different search term, or switch back to all cards."
                action={
                  <button
                    type="button"
                    className="button button-secondary"
                    onClick={() => {
                      setQuery('')
                      setStatusFilter('all')
                    }}
                  >
                    Clear filters
                  </button>
                }
              />
            ) : (
              <div className="review-list">
                {visibleCards.map((card) => (
                  <CardReview
                    key={card.card_id}
                    card={card}
                    reviewer={reviewer}
                    onReview={handleReview}
                  />
                ))}
              </div>
            )}
          </section>

          <details className="panel ledger-panel">
            <summary>
              <span>
                <FileText size={16} aria-hidden="true" />
                Generation ledger
              </span>
              <span className="ledger-counts">
                {pluralise(deck.rejected_candidates.length, 'rejected candidate')} ·{' '}
                {pluralise(deck.duplicates.length, 'duplicate')}
              </span>
            </summary>
            <div className="ledger-body">
              <section>
                <h3>Rejected candidates</h3>
                {deck.rejected_candidates.length === 0 ? (
                  <p className="muted">
                    No candidates were rejected while forging this deck.
                  </p>
                ) : (
                  <ul className="ledger-list">
                    {deck.rejected_candidates.map((candidate) => (
                      <li key={candidate.candidate_id}>
                        <div className="ledger-row">
                          <strong>{candidate.candidate_id}</strong>
                          <Pill tone="info">{ruleLabel(candidate.rule)}</Pill>
                          <span>Page {candidate.page}</span>
                        </div>
                        {candidate.question ? (
                          <p className="ledger-question">{candidate.question}</p>
                        ) : null}
                        <ul className="reason-list">
                          {candidate.reasons.map((reason) => (
                            <li key={reason}>{reason}</li>
                          ))}
                        </ul>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
              <section>
                <h3>Duplicates skipped</h3>
                {deck.duplicates.length === 0 ? (
                  <p className="muted">
                    No near-duplicate cards were detected in this lesson.
                  </p>
                ) : (
                  <ul className="ledger-list">
                    {deck.duplicates.map((duplicate) => (
                      <li key={duplicate.candidate_id}>
                        <div className="ledger-row">
                          <strong>{duplicate.candidate_id}</strong>
                          <span>Page {duplicate.page ?? '—'}</span>
                        </div>
                        <p className="ledger-question">
                          Similar to {duplicate.duplicate_of} ·{' '}
                          {Math.round(duplicate.similarity * 100)}% match
                        </p>
                        {duplicate.question ? (
                          <p className="ledger-question">
                            {duplicate.question}
                          </p>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </div>
          </details>
        </div>

        <aside className="deck-aside">
          <section className="panel compact-panel">
            <span className="eyebrow">Review progress</span>
            <h2>Deck readiness</h2>
            <div
              className="review-bar review-bar-large"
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
            <dl className="summary-list">
              <div>
                <dt>Approved</dt>
                <dd>{review.approved}</dd>
              </div>
              <div>
                <dt>Pending</dt>
                <dd>{review.pending}</dd>
              </div>
              <div>
                <dt>Rejected</dt>
                <dd>{review.rejected}</dd>
              </div>
              <div>
                <dt>Overrides</dt>
                <dd>{review.overrides}</dd>
              </div>
            </dl>
            <p className="fine-print">
              Card status is saved to the deck immediately. Nothing is approved
              automatically.
            </p>
          </section>

          <section
            className="panel export-panel"
            id="export-panel"
            aria-labelledby="export-title"
          >
            <span className="eyebrow">Take it away</span>
            <h2 id="export-title">Export the deck</h2>
            <div className="field">
              <label htmlFor="export-format">Format</label>
              <div className="format-options" id="export-format">
                {(
                  [
                    ['csv', 'CSV', FileSpreadsheet],
                    ['md', 'Markdown', FileText],
                    ['json', 'JSON', FileJson],
                  ] as Array<[ExportFormat, string, typeof FileText]>
                ).map(([value, label, Icon]) => (
                  <label
                    key={value}
                    className={`format-option ${
                      exportFormat === value ? 'selected' : ''
                    }`}
                  >
                    <input
                      type="radio"
                      name="export-format"
                      value={value}
                      checked={exportFormat === value}
                      onChange={() => setExportFormat(value)}
                    />
                    <Icon size={15} aria-hidden="true" />
                    {label}
                  </label>
                ))}
              </div>
            </div>
            <div className="field">
              <label htmlFor="export-status">Include cards</label>
              <select
                id="export-status"
                value={exportStatus}
                onChange={(event) =>
                  setExportStatus(event.target.value as ExportStatus)
                }
              >
                <option value="approved">Approved cards</option>
                <option value="all">All review statuses</option>
                <option value="pending">Pending cards</option>
                <option value="rejected">Rejected cards</option>
              </select>
            </div>
            <label className="inline-check">
              <input
                type="checkbox"
                checked={includeOverrides}
                onChange={(event) => setIncludeOverrides(event.target.checked)}
              />
              <span>
                Include flagged overrides
                <em>Not recommended. Overrides do not match the cited source.</em>
              </span>
            </label>
            <p className="export-count" aria-live="polite">
              {exportableCount === 0
                ? 'No cards match this selection yet.'
                : `${pluralise(exportableCount, 'card')} in this export`}
            </p>
            {exportError ? (
              <div className="inline-alert inline-alert-small" role="alert">
                <AlertTriangle size={16} aria-hidden="true" />
                <p>{exportError}</p>
              </div>
            ) : null}
            {lastExport ? (
              <div className="inline-note" role="status">
                <CheckCircle2 size={16} aria-hidden="true" />
                <span>Downloaded {lastExport}</span>
              </div>
            ) : null}
            <button
              type="button"
              className="button button-primary export-button"
              onClick={() => void handleExport()}
              disabled={exporting || exportableCount === 0}
            >
              {exporting ? (
                <LoaderCircle size={16} className="spin" aria-hidden="true" />
              ) : (
                <Download size={16} />
              )}
              {exporting ? 'Building export' : 'Download export'}
            </button>
            <p className="fine-print">
              Ungrounded cards are never exported. Default export contains
              approved, grounded cards only.
            </p>
          </section>

          <section className="panel compact-panel">
            <span className="eyebrow">Deck record</span>
            <h2>Source and trace</h2>
            <dl className="summary-list summary-list-stack">
              <div>
                <dt>Deck ID</dt>
                <dd className="mono">{deck.deck_id}</dd>
              </div>
              <div>
                <dt>Source</dt>
                <dd>{deck.lesson.source}</dd>
              </div>
              <div>
                <dt>Pages covered</dt>
                <dd>
                  {deck.summary.pages_covered.length > 0
                    ? deck.summary.pages_covered.join(', ')
                    : 'None'}
                </dd>
              </div>
              <div>
                <dt>Candidates</dt>
                <dd>
                  {deck.summary.candidate_count} found ·{' '}
                  {deck.summary.rejected_count} rejected ·{' '}
                  {deck.summary.duplicate_count} duplicate
                </dd>
              </div>
            </dl>
            <Link to="/how-it-works" className="text-link">
              How checking works <ArrowRight size={14} />
            </Link>
          </section>
        </aside>
      </div>
    </>
  )
}
