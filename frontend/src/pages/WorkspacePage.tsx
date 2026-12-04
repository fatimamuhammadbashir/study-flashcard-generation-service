import type { ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  ArrowRight,
  BookOpenCheck,
  FolderOpen,
  Layers3,
  Scale,
  ShieldCheck,
  TriangleAlert,
  WandSparkles,
} from 'lucide-react'
import { LessonComposer } from '../components/LessonComposer'
import { PageHeader } from '../components/PageHeader'
import { ErrorState, LoadingState } from '../components/States'
import { useToast } from '../components/ToastProvider'
import { useMeta } from '../hooks/useApiResources'
import type { SavedDeck } from '../types'
import { formatNumber, pluralise } from '../utils'

function Stat({
  label,
  value,
  hint,
  icon,
  to,
}: {
  label: string
  value: string | number
  hint: string
  icon: ReactNode
  to?: string
}) {
  const body = (
    <>
      <span className="stat-icon" aria-hidden="true">
        {icon}
      </span>
      <span className="stat-copy">
        <span className="stat-label">{label}</span>
        <strong>{value}</strong>
        <em>{hint}</em>
      </span>
    </>
  )
  return to ? (
    <Link to={to} className="stat stat-link">
      {body}
    </Link>
  ) : (
    <div className="stat">{body}</div>
  )
}

export default function WorkspacePage() {
  const meta = useMeta()
  const navigate = useNavigate()
  const { pushToast } = useToast()

  function handleGenerated(saved: SavedDeck) {
    pushToast(
      'success',
      'Deck forged',
      `${pluralise(saved.deck.cards.length, 'card')} generated and saved for review.`,
    )
    navigate(`/decks/${saved.deck.deck_id}`)
  }

  return (
    <>
      <PageHeader
        eyebrow="Flashcard workshop"
        title="Forge a deck that can prove every answer."
        description="Turn lesson text into cited question-and-answer cards. Every answer is checked against its source page before a teacher can approve it."
        action={
          <Link to="/decks" className="button button-secondary">
            <FolderOpen size={16} />
            Saved decks
          </Link>
        }
      />

      {meta.data ? (
        <div className="stat-strip" aria-label="Workshop overview">
          <Stat
            label="Saved decks"
            value={formatNumber(meta.data.counts.saved_decks)}
            hint="Stored on this service"
            icon={<Layers3 size={18} />}
            to="/decks"
          />
          <Stat
            label="Sample lessons"
            value={formatNumber(meta.data.lessons.length)}
            hint="Synthetic, ready to load"
            icon={<BookOpenCheck size={18} />}
          />
          <Stat
            label="Cards per deck"
            value={formatNumber(meta.data.generation.max_cards)}
            hint="Deterministic generation cap"
            icon={<WandSparkles size={18} />}
          />
          <Stat
            label="Logged edge cases"
            value={formatNumber(meta.data.counts.failures_logged)}
            hint="Rejections, duplicates, overrides"
            icon={<TriangleAlert size={18} />}
            to="/failures"
          />
        </div>
      ) : null}

      <div className="workspace-grid">
        <div className="workspace-main">
          {meta.loading ? (
            <section className="panel">
              <LoadingState label="Loading the workshop" rows={5} />
            </section>
          ) : meta.error || !meta.data ? (
            <ErrorState
              title="The workshop could not load"
              message={
                meta.error ??
                'The Lesson Foundry service did not return its configuration.'
              }
              onRetry={meta.reload}
            />
          ) : (
            <LessonComposer meta={meta.data} onGenerated={handleGenerated} />
          )}
        </div>

        <aside className="workspace-aside" aria-label="How Lesson Foundry works">
          <section className="panel compact-panel">
            <span className="eyebrow">The process</span>
            <h2>Three passes, no guessing</h2>
            <ol className="step-list">
              <li>
                <span className="step-number">1</span>
                <div>
                  <strong>Parse by page</strong>
                  <p>
                    The lesson is split into pages and sentences. JSON lessons keep
                    their declared page list.
                  </p>
                </div>
              </li>
              <li>
                <span className="step-number">2</span>
                <div>
                  <strong>Generate from rules</strong>
                  <p>
                    Definitions, cloze sentences, dates and lists become candidate
                    cards. Near-duplicates are merged out.
                  </p>
                </div>
              </li>
              <li>
                <span className="step-number">3</span>
                <div>
                  <strong>Verify the evidence</strong>
                  <p>
                    Each answer must appear in the lesson, on its cited page, and
                    inside the quoted source excerpt.
                  </p>
                </div>
              </li>
            </ol>
            <Link to="/how-it-works" className="text-link">
              Read the full pipeline <ArrowRight size={14} />
            </Link>
          </section>

          <section className="panel guardrail-panel">
            <div className="guardrail-icon" aria-hidden="true">
              <ShieldCheck size={22} />
            </div>
            <h2>Built for teacher judgement</h2>
            <ul className="check-list">
              <li>
                <Scale size={15} aria-hidden="true" />
                Cards start pending. Nothing is auto-approved.
              </li>
              <li>
                <ShieldCheck size={15} aria-hidden="true" />
                Unsupported edits can be saved only as flagged overrides.
              </li>
              <li>
                <BookOpenCheck size={15} aria-hidden="true" />
                Default exports contain approved, grounded cards only.
              </li>
            </ul>
            <p className="fine-print">
              Failure logs record rule names, page numbers and reasons — never
              lesson text, excerpts or answers.
            </p>
          </section>
        </aside>
      </div>
    </>
  )
}
