import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BookOpenCheck,
  CheckCircle2,
  ClipboardCheck,
  Copy,
  FileJson,
  FileText,
  Hammer,
  Layers3,
  Scale,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  TriangleAlert,
} from 'lucide-react'
import { PageHeader } from '../components/PageHeader'
import { Pill } from '../components/Pill'
import { useMeta } from '../hooks/useApiResources'
import { formatNumber } from '../utils'

export default function HowItWorksPage() {
  const meta = useMeta()
  const limits = meta.data?.input
  const generation = meta.data?.generation

  return (
    <>
      <PageHeader
        eyebrow="How it works"
        title="Rules in, cited cards out."
        description="Lesson Foundry is a deterministic flashcard workshop. It does not call an external model, invent facts or approve its own output — every card is built from a sentence and checked against its page."
        action={
          <Link to="/" className="button button-primary">
            <Hammer size={16} /> Try the workshop
          </Link>
        }
      />

      <div className="how-grid">
        <div className="how-main">
          <section className="panel how-section">
            <div className="how-heading">
              <span className="how-icon">
                <FileText size={20} aria-hidden="true" />
              </span>
              <div>
                <span className="eyebrow">Step 1 · Input</span>
                <h2>Lessons keep their page structure</h2>
              </div>
            </div>
            <p>
              Paste plain text, upload a UTF-8 file, or load one of the synthetic
              samples. Text lessons use page markers so every card can point back
              to a page:
            </p>
            <pre className="code-sample">{`Lesson Title
--- Page 1 ---
Photosynthesis is the process by which green plants make food using sunlight.
--- Page 2 ---
Chloroplasts are organelles found in plant cells.`}</pre>
            <p>
              <code>[Page 1]</code> markers also work. Text without markers becomes
              page 1. JSON lessons declare their own title, subject and page list:
            </p>
            <pre className="code-sample">{`{
  "title": "Photosynthesis",
  "subject": "Science",
  "pages": [{ "page": 1, "text": "..." }]
}`}</pre>
            <div className="limit-grid">
              <div>
                <span>Lesson size</span>
                <strong>
                  {limits
                    ? `${formatNumber(limits.min_characters)}–${formatNumber(limits.max_characters)}`
                    : 'Validated'}{' '}
                  characters
                </strong>
              </div>
              <div>
                <span>Pages</span>
                <strong>
                  Up to {limits ? formatNumber(limits.max_pages) : '30'} per lesson
                </strong>
              </div>
              <div>
                <span>Accepted files</span>
                <strong>.txt · .md · .json</strong>
              </div>
            </div>
          </section>

          <section className="panel how-section">
            <div className="how-heading">
              <span className="how-icon">
                <Sparkles size={20} aria-hidden="true" />
              </span>
              <div>
                <span className="eyebrow">Step 2 · Generation</span>
                <h2>Four sentence rules propose the cards</h2>
              </div>
            </div>
            <div className="rule-grid">
              <div className="rule-card">
                <Pill tone="info">Definition</Pill>
                <p>
                  Sentences with “is”, “are” or “means” become “What is …?”
                  questions with the definition as the answer.
                </p>
              </div>
              <div className="rule-card">
                <Pill tone="info">Fill the gap</Pill>
                <p>
                  A key term is removed from a sentence to make a cloze prompt.
                  The removed phrase is the answer.
                </p>
              </div>
              <div className="rule-card">
                <Pill tone="info">Date</Pill>
                <p>
                  A sentence with a year becomes a “When did …?” question. The
                  date must be present in the source.
                </p>
              </div>
              <div className="rule-card">
                <Pill tone="info">List</Pill>
                <p>
                  Explicit lists of items become questions about the items named
                  in the sentence.
                </p>
              </div>
            </div>
            <p>
              Generation stops at{' '}
              <strong>
                {generation
                  ? formatNumber(generation.max_cards)
                  : 'the configured maximum'}{' '}
                candidates
              </strong>
              . It is not a language model: the rules are lexical and deliberately
              conservative, so unusual phrasing may produce fewer cards.
            </p>
          </section>

          <section className="panel how-section">
            <div className="how-heading">
              <span className="how-icon">
                <ShieldCheck size={20} aria-hidden="true" />
              </span>
              <div>
                <span className="eyebrow">Step 3 · Grounding</span>
                <h2>Every answer must survive the checklist</h2>
              </div>
            </div>
            <ul className="how-checklist">
              <li>
                <CheckCircle2 size={16} aria-hidden="true" />
                Question and answer are present and not identical.
              </li>
              <li>
                <CheckCircle2 size={16} aria-hidden="true" />
                The cited page exists in the lesson.
              </li>
              <li>
                <CheckCircle2 size={16} aria-hidden="true" />
                A source excerpt is present and appears on that page.
              </li>
              <li>
                <CheckCircle2 size={16} aria-hidden="true" />
                The answer appears as a whole phrase in the full lesson, on the
                cited page, and inside the excerpt.
              </li>
              <li>
                <CheckCircle2 size={16} aria-hidden="true" />
                The question term is not a vague pronoun such as “it” or “this”.
              </li>
              <li>
                <CheckCircle2 size={16} aria-hidden="true" />
                The answer is not generic, and both answer and question meet their
                length limits.
              </li>
            </ul>
            <p>
              Matching uses word boundaries, so <code>cat</code> will not pass just
              because the lesson contains <code>category</code>. A candidate must
              pass every check. Failures are kept in the deck ledger with reasons,
              never silently dropped.
            </p>
          </section>

          <section className="panel how-section">
            <div className="how-heading">
              <span className="how-icon">
                <Copy size={20} aria-hidden="true" />
              </span>
              <div>
                <span className="eyebrow">Step 4 · Duplicates</span>
                <h2>Near-identical cards are skipped, not stacked</h2>
              </div>
            </div>
            <p>
              Candidate questions and answers are normalised and compared with the
              cards already accepted. A match at or above{' '}
              <strong>
                {generation
                  ? Math.round(generation.duplicate_similarity * 100)
                  : '82'}
                % similarity
              </strong>{' '}
              is recorded as a duplicate and left out of the deck. The checker is
              lexical and conservative: it catches repeated wording, not
              paraphrases.
            </p>
          </section>

          <section className="panel how-section">
            <div className="how-heading">
              <span className="how-icon">
                <Scale size={20} aria-hidden="true" />
              </span>
              <div>
                <span className="eyebrow">Step 5 · Review</span>
                <h2>The teacher decides what is approved</h2>
              </div>
            </div>
            <div className="review-flow">
              <div>
                <Pill tone="neutral">Pending</Pill>
                <p>Every generated card starts here. Nothing is auto-approved.</p>
              </div>
              <span className="flow-arrow" aria-hidden="true">
                <ArrowRight size={16} />
              </span>
              <div>
                <Pill tone="success">Approved</Pill>
                <p>
                  A grounded card the teacher has checked. Eligible for the default
                  export.
                </p>
              </div>
              <span className="flow-arrow" aria-hidden="true">
                <ArrowRight size={16} />
              </span>
              <div>
                <Pill tone="danger">Rejected</Pill>
                <p>
                  Kept with its review history so the decision remains auditable.
                </p>
              </div>
            </div>
            <p>
              Editing replaces the question and answer and re-runs validation. If
              the edit is not supported by the source, it is refused. A teacher may
              save it deliberately as a flagged override; that card is marked{' '}
              <Pill tone="warning">Override</Pill>, makes the deck{' '}
              <strong>needs attention</strong>, and is excluded from default
              exports.
            </p>
          </section>

          <section className="panel how-section">
            <div className="how-heading">
              <span className="how-icon">
                <DownloadIcon />
              </span>
              <div>
                <span className="eyebrow">Step 6 · Export</span>
                <h2>What leaves the workshop</h2>
              </div>
            </div>
            <div className="export-rules">
              <div>
                <Layers3 size={17} aria-hidden="true" />
                <div>
                  <strong>CSV, Markdown or JSON</strong>
                  <p>
                    Exports include the card, answer, page, source excerpt, review
                    status and override flag.
                  </p>
                </div>
              </div>
              <div>
                <ShieldCheck size={17} aria-hidden="true" />
                <div>
                  <strong>Fresh grounding at export</strong>
                  <p>
                    Cards are revalidated when exported. Default export contains
                    approved, grounded cards only.
                  </p>
                </div>
              </div>
              <div>
                <ShieldAlert size={17} aria-hidden="true" />
                <div>
                  <strong>Overrides stay opt-in</strong>
                  <p>
                    Unsourced cards are never exported silently. Including
                    overrides is an explicit, separate choice.
                  </p>
                </div>
              </div>
            </div>
          </section>

          <section className="panel how-section">
            <div className="how-heading">
              <span className="how-icon">
                <TriangleAlert size={20} aria-hidden="true" />
              </span>
              <div>
                <span className="eyebrow">Step 7 · Audit</span>
                <h2>The failure log records causes, not content</h2>
              </div>
            </div>
            <p>
              Rejected candidates, duplicates and unsupported edit attempts create
              JSONL events with a deck ID, candidate or card ID, page number, rule
              and reasons. The log intentionally excludes lesson text, source
              excerpts and full answers. The deck itself keeps its lesson snapshot
              so edits and exports can be revalidated later.
            </p>
          </section>

          <section className="panel tech-panel">
            <div>
              <span className="eyebrow">Honest technology</span>
              <h2>No hidden model, no invented facts</h2>
              <p>
                The backend is Python standard library only. The frontend is React
                and Vite. There are no API keys, external AI calls, generated
                statistics or confidence scores. The only claims a card makes are
                the ones its source excerpt can support.
              </p>
            </div>
            <div className="tech-badges">
              <Pill tone="success">Deterministic rules</Pill>
              <Pill tone="success">Cited pages</Pill>
              <Pill tone="success">Teacher approval</Pill>
              <Pill tone="success">No external AI</Pill>
            </div>
          </section>
        </div>

        <aside className="how-aside">
          <section className="panel compact-panel">
            <BookOpenCheck size={20} aria-hidden="true" />
            <h2>In one sentence</h2>
            <p>
              Lesson Foundry extracts candidate facts with fixed rules, proves each
              answer against its cited page, and leaves approval and export choices
              to a teacher.
            </p>
            <Link to="/" className="button button-primary">
              Forge a deck <ArrowRight size={15} />
            </Link>
          </section>

          <section className="panel compact-panel">
            <ClipboardCheck size={20} aria-hidden="true" />
            <h2>Good source material</h2>
            <ul className="check-list">
              <li>Complete sentences with clear subjects.</li>
              <li>Definitions using “is”, “are” or “means”.</li>
              <li>Dates written with a four-digit year.</li>
              <li>Page markers that match the real lesson pages.</li>
            </ul>
          </section>

          <section className="panel compact-panel">
            <FileJson size={20} aria-hidden="true" />
            <h2>Deterministic, not magic</h2>
            <p className="fine-print">
              Same rules, same lesson, same candidate cards. Deck IDs and timestamps
              differ per run because they identify a stored deck.
            </p>
          </section>
        </aside>
      </div>
    </>
  )
}

function DownloadIcon() {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
      <polyline points="7 10 12 15 17 10" />
      <line x1="12" y1="15" x2="12" y2="3" />
    </svg>
  )
}
