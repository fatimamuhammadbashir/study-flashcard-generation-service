import { useState } from 'react'
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  ChevronDown,
  History,
  Pencil,
  ShieldAlert,
  ShieldCheck,
  X,
  XCircle,
} from 'lucide-react'
import { ApiError } from '../api'
import type { Card, ReviewRequest } from '../types'
import { cardStatusLabel, cardStatusTone, ruleLabel } from '../utils'
import { Pill } from './Pill'

interface CardReviewProps {
  card: Card
  reviewer: string
  onReview: (request: ReviewRequest) => Promise<ApiError | null>
}

export function CardReview({ card, reviewer, onReview }: CardReviewProps) {
  const [editing, setEditing] = useState(false)
  const [question, setQuestion] = useState(card.question)
  const [answer, setAnswer] = useState(card.answer)
  const [note, setNote] = useState('')
  const [saving, setSaving] = useState(false)
  const [action, setAction] = useState<'approve' | 'reject' | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [needsOverride, setNeedsOverride] = useState(false)
  const [overrideAccepted, setOverrideAccepted] = useState(false)

  function startEditing() {
    setQuestion(card.question)
    setAnswer(card.answer)
    setNote('')
    setError(null)
    setNeedsOverride(false)
    setOverrideAccepted(false)
    setEditing(true)
  }

  async function submitAction(next: 'approve' | 'reject') {
    setAction(next)
    setError(null)
    const problem = await onReview({
      action: next,
      card_id: card.card_id,
      actor: reviewer.trim() || 'Teacher',
    })
    setError(problem)
    setAction(null)
  }

  async function submitEdit() {
    if (!question.trim() || !answer.trim()) {
      setError(
        new ApiError({
          type: 'validation_error',
          message: 'A question and answer are both required.',
        }),
      )
      return
    }
    setSaving(true)
    setError(null)
    const problem = await onReview({
      action: 'edit',
      card_id: card.card_id,
      question: question.trim(),
      answer: answer.trim(),
      actor: reviewer.trim() || 'Teacher',
      note: note.trim(),
      allow_unsupported: overrideAccepted,
    })
    setSaving(false)
    if (!problem) {
      setEditing(false)
      setNeedsOverride(false)
      setOverrideAccepted(false)
      return
    }
    setError(problem)
    if (problem.type === 'grounding_error') setNeedsOverride(true)
  }

  const approveBlocked = !card.grounding.grounded && !card.override
  const groundingChecks = card.grounding.checks.filter((check) => !check.passed)

  return (
    <article
      className={`review-card review-${card.status}`}
      aria-labelledby={`card-title-${card.card_id}`}
    >
      <header className="review-card-head">
        <div className="card-ident">
          <span className="card-number">{card.card_id}</span>
          <Pill tone={cardStatusTone(card.status)}>
            {cardStatusLabel(card.status)}
          </Pill>
          <Pill
            tone={card.grounding.grounded ? 'success' : 'danger'}
            title={
              card.grounding.grounded
                ? 'Every grounding check passed.'
                : 'This card does not match its cited source.'
            }
          >
            {card.grounding.grounded ? (
              <ShieldCheck size={12} aria-hidden="true" />
            ) : (
              <ShieldAlert size={12} aria-hidden="true" />
            )}
            {card.grounding.grounded ? 'Grounded' : 'Ungrounded'}
          </Pill>
          {card.override ? <Pill tone="warning">Override</Pill> : null}
          <Pill tone="info">{ruleLabel(card.rule)}</Pill>
        </div>
        <a className="page-tag" href={`#page-${card.page}`}>
          Page {card.page}
        </a>
      </header>

      <div className="review-card-body">
        <h3 id={`card-title-${card.card_id}`}>{card.question}</h3>
        <div className="answer-block">
          <span className="answer-label">Answer</span>
          <p>{card.answer}</p>
        </div>
        <blockquote className="excerpt">
          <span>Source excerpt</span>
          <p>{card.source_excerpt}</p>
        </blockquote>

        {!card.grounding.grounded ? (
          <div className="grounding-warning">
            <AlertTriangle size={16} aria-hidden="true" />
            <div>
              <strong>This card no longer matches its source.</strong>
              {groundingChecks.length > 0 ? (
                <ul>
                  {groundingChecks.map((check) => (
                    <li key={check.id}>{check.detail}</li>
                  ))}
                </ul>
              ) : null}
              <p>
                Edit the card to restore the evidence, or save a deliberate
                override. Overrides are flagged and excluded from default
                exports.
              </p>
            </div>
          </div>
        ) : null}

        {error && !editing ? (
          <div className="inline-alert inline-alert-small" role="alert">
            <AlertTriangle size={16} aria-hidden="true" />
            <p>{error.message}</p>
            <button
              type="button"
              className="icon-button"
              aria-label="Dismiss card error"
              onClick={() => setError(null)}
            >
              <X size={14} />
            </button>
          </div>
        ) : null}

        {editing ? (
          <form
            className="edit-form"
            onSubmit={(event) => {
              event.preventDefault()
              void submitEdit()
            }}
          >
            <div className="field">
              <label htmlFor={`edit-question-${card.card_id}`}>Question</label>
              <textarea
                id={`edit-question-${card.card_id}`}
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                rows={2}
                maxLength={300}
              />
            </div>
            <div className="field">
              <label htmlFor={`edit-answer-${card.card_id}`}>Answer</label>
              <textarea
                id={`edit-answer-${card.card_id}`}
                value={answer}
                onChange={(event) => setAnswer(event.target.value)}
                rows={2}
                maxLength={300}
              />
            </div>
            <div className="field">
              <label htmlFor={`edit-note-${card.card_id}`}>
                Review note (optional)
              </label>
              <input
                id={`edit-note-${card.card_id}`}
                value={note}
                onChange={(event) => setNote(event.target.value)}
                placeholder="Why this change was made"
                maxLength={500}
              />
            </div>

            {error ? (
              <div className="inline-alert inline-alert-small" role="alert">
                <AlertTriangle size={16} aria-hidden="true" />
                <div>
                  <strong>That edit was not saved</strong>
                  <p>{error.message}</p>
                </div>
              </div>
            ) : null}

            {needsOverride ? (
              <label className="override-check">
                <input
                  type="checkbox"
                  checked={overrideAccepted}
                  onChange={(event) => setOverrideAccepted(event.target.checked)}
                />
                <span>
                  <strong>Save as an unsupported override</strong>
                  <em>
                    The answer does not appear in the cited page. The card will
                    be flagged, counted separately and excluded from default
                    exports.
                  </em>
                </span>
              </label>
            ) : null}

            <div className="edit-actions">
              <button
                type="submit"
                className="button button-primary button-small"
                disabled={saving}
              >
                <Check size={15} />
                {saving ? 'Saving' : 'Save edit'}
              </button>
              <button
                type="button"
                className="button button-ghost button-small"
                onClick={() => {
                  setEditing(false)
                  setError(null)
                  setNeedsOverride(false)
                }}
                disabled={saving}
              >
                Cancel
              </button>
            </div>
          </form>
        ) : (
          <div className="review-card-foot">
            <div className="card-history-summary">
              <History size={14} aria-hidden="true" />
              {card.review_history.length === 0
                ? 'No review actions yet'
                : `${card.review_history.length} review ${
                    card.review_history.length === 1 ? 'action' : 'actions'
                  }`}
              {card.override ? ' · revision ' + card.revision : ''}
            </div>
            <div className="card-actions">
              <button
                type="button"
                className="button button-approve button-small"
                onClick={() => void submitAction('approve')}
                disabled={action !== null || approveBlocked}
                title={
                  approveBlocked
                    ? 'Ungrounded cards cannot be approved until the evidence is fixed or an override is saved.'
                    : undefined
                }
              >
                <CheckCircle2 size={15} />
                {action === 'approve' ? 'Approving' : 'Approve'}
              </button>
              <button
                type="button"
                className="button button-reject button-small"
                onClick={() => void submitAction('reject')}
                disabled={action !== null}
              >
                <XCircle size={15} />
                {action === 'reject' ? 'Rejecting' : 'Reject'}
              </button>
              <button
                type="button"
                className="button button-secondary button-small"
                onClick={startEditing}
                disabled={action !== null}
              >
                <Pencil size={14} />
                Edit
              </button>
            </div>
          </div>
        )}

        <details className="card-details">
          <summary>
            <ChevronDown size={14} aria-hidden="true" />
            Grounding evidence ({card.grounding.checks.length} checks)
          </summary>
          <ul className="check-grid">
            {card.grounding.checks.map((check) => (
              <li
                key={check.id}
                className={check.passed ? 'check-pass' : 'check-fail'}
              >
                {check.passed ? (
                  <CheckCircle2 size={13} aria-hidden="true" />
                ) : (
                  <XCircle size={13} aria-hidden="true" />
                )}
                <span>{check.detail}</span>
              </li>
            ))}
          </ul>
        </details>

        {card.review_history.length > 0 ? (
          <details className="card-details">
            <summary>
              <ChevronDown size={14} aria-hidden="true" />
              Review trail
            </summary>
            <ol className="history-list">
              {card.review_history.map((entry, index) => (
                <li key={`${entry.timestamp_utc}-${index}`}>
                  <strong>{entry.action}</strong> by {entry.actor}
                  {entry.note ? ` — ${entry.note}` : ''}
                  <span>{entry.timestamp_utc}</span>
                </li>
              ))}
            </ol>
          </details>
        ) : null}
      </div>
    </article>
  )
}
