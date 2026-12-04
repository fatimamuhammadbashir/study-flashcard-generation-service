import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowUpRight,
  Copy,
  Filter,
  History,
  ShieldAlert,
  TriangleAlert,
} from 'lucide-react'
import { PageHeader } from '../components/PageHeader'
import { Pill } from '../components/Pill'
import { EmptyState, ErrorState, LoadingState } from '../components/States'
import { useFailures } from '../hooks/useApiResources'
import type { FailureRecord } from '../types'
import { eventLabel, formatTimestamp, pluralise, ruleLabel } from '../utils'

type EventFilter = 'all' | FailureRecord['event']

const eventFilters: Array<[EventFilter, string]> = [
  ['all', 'All events'],
  ['generation_rejected', 'Rejected candidates'],
  ['duplicate', 'Duplicates'],
  ['unsupported_edit', 'Unsupported edits'],
]

function eventTone(
  event: FailureRecord['event'],
): 'warning' | 'info' | 'danger' {
  if (event === 'unsupported_edit') return 'danger'
  if (event === 'duplicate') return 'info'
  return 'warning'
}

function eventIcon(event: FailureRecord['event']) {
  if (event === 'duplicate') return <Copy size={15} aria-hidden="true" />
  if (event === 'unsupported_edit')
    return <ShieldAlert size={15} aria-hidden="true" />
  return <TriangleAlert size={15} aria-hidden="true" />
}

export default function FailuresPage() {
  const failures = useFailures()
  const [event, setEvent] = useState<EventFilter>('all')
  const [query, setQuery] = useState('')

  const counts = useMemo<Record<EventFilter, number>>(() => {
    const records = failures.data?.records ?? []
    return {
      all: records.length,
      generation_rejected: records.filter(
        (record) => record.event === 'generation_rejected',
      ).length,
      duplicate: records.filter((record) => record.event === 'duplicate').length,
      unsupported_edit: records.filter(
        (record) => record.event === 'unsupported_edit',
      ).length,
    }
  }, [failures.data])

  const visible = useMemo(() => {
    const records = failures.data?.records ?? []
    const needle = query.trim().toLowerCase()
    return records
      .filter((record) => event === 'all' || record.event === event)
      .filter((record) => {
        if (!needle) return true
        return [
          record.deck_id,
          record.card_id ?? '',
          record.candidate_id ?? '',
          record.rule ?? '',
          record.actor ?? '',
          ...(record.reasons ?? []),
        ]
          .join(' ')
          .toLowerCase()
          .includes(needle)
      })
      .reverse()
  }, [event, failures.data, query])

  return (
    <>
      <PageHeader
        eyebrow="Audit trail"
        title="See what the forge rejected, and why."
        description="This log records rule rejections, duplicate candidates and unsupported edits so quality problems can be inspected without exposing lesson content."
      />

      <div className="privacy-strip">
        <ShieldAlert size={17} aria-hidden="true" />
        <p>
          <strong>Privacy by design.</strong> Failure records contain identifiers,
          page numbers, rule names and reasons only. Lesson text, source excerpts
          and full answers are never written to this log.
        </p>
      </div>

      {failures.data ? (
        <div className="library-toolbar failure-toolbar">
          <div className="search-field">
            <Filter size={16} aria-hidden="true" />
            <label htmlFor="failure-search" className="visually-hidden">
              Search failure records
            </label>
            <input
              id="failure-search"
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search deck, card, rule or reason"
            />
          </div>
          <div className="segmented" role="group" aria-label="Filter events">
            {eventFilters.map(([value, label]: [EventFilter, string]) => (
              <button
                key={value}
                type="button"
                className={`segment ${event === value ? 'active' : ''}`}
                aria-pressed={event === value}
                onClick={() => setEvent(value)}
              >
                {label}
                <span className="segment-count">{counts[value]}</span>
              </button>
            ))}
          </div>
          <span className="result-count">
            {visible.length} of {failures.data.count}
          </span>
        </div>
      ) : null}

      {failures.loading ? (
        <section className="panel">
          <LoadingState label="Reading the failure log" rows={5} />
        </section>
      ) : failures.error ? (
        <ErrorState
          title="The failure log could not be read"
          message={failures.error}
          onRetry={failures.reload}
        />
      ) : failures.data && failures.data.count === 0 ? (
        <EmptyState
          icon={<History size={22} />}
          title="No edge cases logged"
          message="Rejected candidates, near-duplicates and unsupported edits will appear here after the forge encounters them."
          action={
            <Link to="/" className="button button-primary">
              Forge a deck
            </Link>
          }
        />
      ) : visible.length === 0 ? (
        <EmptyState
          icon={<AlertTriangle size={22} />}
          title="No events match those filters"
          message="Try another event type or clear the search."
          action={
            <button
              type="button"
              className="button button-secondary"
              onClick={() => {
                setEvent('all')
                setQuery('')
              }}
            >
              Clear filters
            </button>
          }
        />
      ) : (
        <ol className="failure-list">
          {visible.map((record, index) => (
            <li
              key={`${record.timestamp_utc}-${record.candidate_id ?? record.card_id ?? index}`}
              className="failure-card"
            >
              <div className="failure-head">
                <Pill tone={eventTone(record.event)}>
                  {eventIcon(record.event)}
                  {eventLabel(record.event)}
                </Pill>
                <span className="failure-time">
                  {formatTimestamp(record.timestamp_utc)}
                </span>
                {record.overridden === true ? (
                  <Pill tone="danger">Override saved</Pill>
                ) : null}
              </div>

              <div className="failure-meta">
                <Link
                  to={`/decks/${encodeURIComponent(record.deck_id)}`}
                  className="text-link mono"
                >
                  {record.deck_id} <ArrowUpRight size={13} />
                </Link>
                {record.candidate_id ? (
                  <span className="mono">{record.candidate_id}</span>
                ) : null}
                {record.card_id ? (
                  <span className="mono">{record.card_id}</span>
                ) : null}
                {record.actor ? <span>by {record.actor}</span> : null}
              </div>

              <div className="failure-detail">
                {record.event === 'generation_rejected' ? (
                  <>
                    <p>
                      {record.rule ? ruleLabel(record.rule) : 'Candidate'} on page{' '}
                      {record.page ?? '—'} did not meet the grounding rules.
                    </p>
                    {record.reasons && record.reasons.length > 0 ? (
                      <ul className="reason-list">
                        {record.reasons.map((reason) => (
                          <li key={reason}>{reason}</li>
                        ))}
                      </ul>
                    ) : null}
                  </>
                ) : null}

                {record.event === 'duplicate' ? (
                  <p>
                    {record.candidate_id ?? 'Candidate'} was{' '}
                    {Math.round((record.similarity ?? 0) * 100)}% similar to{' '}
                    {record.duplicate_of ?? 'an existing card'} and was skipped.
                  </p>
                ) : null}

                {record.event === 'unsupported_edit' ? (
                  <>
                    <p>
                      {record.card_id ?? 'A card'} was edited in a way that the
                      source does not support.
                      {record.overridden
                        ? ' The reviewer saved it as a flagged override.'
                        : ' The edit was not saved.'}
                    </p>
                    {record.reasons && record.reasons.length > 0 ? (
                      <ul className="reason-list">
                        {record.reasons.map((reason) => (
                          <li key={reason}>{reason}</li>
                        ))}
                      </ul>
                    ) : null}
                  </>
                ) : null}
              </div>
            </li>
          ))}
        </ol>
      )}

      {failures.data && failures.data.count > 0 ? (
        <p className="log-footnote">
          Showing the newest {pluralise(visible.length, 'event')} from a log of{' '}
          {pluralise(failures.data.count, 'event')}.
        </p>
      ) : null}
    </>
  )
}
