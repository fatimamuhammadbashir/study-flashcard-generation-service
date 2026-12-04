import { useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileUp,
  Hammer,
  LoaderCircle,
  ScanText,
  X,
} from 'lucide-react'
import { api, ApiError } from '../api'
import type {
  LessonDetail,
  Meta,
  SavedDeck,
  ValidationReport,
} from '../types'
import { detectedFormat, formatNumber, pluralise, readTextFile } from '../utils'

interface LessonComposerProps {
  meta: Meta
  onGenerated: (saved: SavedDeck) => void
}

interface FormState {
  text: string
  source: string
  title: string
  subject: string
  format: 'text' | 'json'
}

const emptyForm: FormState = {
  text: '',
  source: 'pasted-lesson.txt',
  title: '',
  subject: '',
  format: 'text',
}

function messageFor(error: unknown): string {
  if (error instanceof ApiError || error instanceof Error) return error.message
  return 'The lesson could not be processed.'
}

export function LessonComposer({ meta, onGenerated }: LessonComposerProps) {
  const [form, setForm] = useState<FormState>(emptyForm)
  const [validation, setValidation] = useState<ValidationReport | null>(null)
  const [checking, setChecking] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [sampleLoading, setSampleLoading] = useState<string | null>(null)
  const [fileName, setFileName] = useState<string | null>(null)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    setValidation(null)
  }, [form.text, form.source, form.format])

  function update<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((current) => ({ ...current, [key]: value }))
    setError(null)
    setNotice(null)
  }

  function validateBeforeSend(): string | null {
    const characters = form.text.trim().length
    if (!characters) {
      return 'Paste a lesson, choose a file, or load a sample first.'
    }
    if (characters < meta.input.min_characters) {
      return `Add at least ${meta.input.min_characters} characters. This lesson has ${characters}.`
    }
    if (form.text.length > meta.input.max_characters) {
      return `Keep the lesson under ${formatNumber(meta.input.max_characters)} characters.`
    }
    if (!form.source.trim()) {
      return 'Add a source label so every card can be traced back.'
    }
    return null
  }

  async function checkLesson() {
    const problem = validateBeforeSend()
    if (problem) {
      setError(problem)
      return
    }
    setChecking(true)
    setError(null)
    setNotice(null)
    try {
      const report = await api.validate({
        text: form.text,
        source: form.source.trim(),
        format: form.format,
        title: form.title.trim() || undefined,
        subject: form.subject.trim() || undefined,
      })
      setValidation(report)
      setNotice('Lesson checked. Review the pages, then forge the deck.')
    } catch (cause) {
      setError(messageFor(cause))
    } finally {
      setChecking(false)
    }
  }

  async function generateDeck() {
    const problem = validateBeforeSend()
    if (problem) {
      setError(problem)
      return
    }
    setGenerating(true)
    setError(null)
    setNotice(null)
    try {
      const saved = await api.generate({
        text: form.text,
        source: form.source.trim(),
        format: form.format,
        title: form.title.trim() || undefined,
        subject: form.subject.trim() || undefined,
      })
      onGenerated(saved)
    } catch (cause) {
      setError(messageFor(cause))
    } finally {
      setGenerating(false)
    }
  }

  async function loadSample(lessonId: string) {
    setSampleLoading(lessonId)
    setError(null)
    setNotice(null)
    try {
      const lesson: LessonDetail = await api.lesson(lessonId)
      setForm({
        text: lesson.text,
        source: lesson.filename,
        title: lesson.title,
        subject: lesson.subject === 'General' ? '' : lesson.subject,
        format: lesson.format,
      })
      setFileName(null)
      setValidation(null)
      setNotice(`Loaded "${lesson.title}". Check it, or forge the deck now.`)
      window.requestAnimationFrame(() => textareaRef.current?.focus())
    } catch (cause) {
      setError(messageFor(cause))
    } finally {
      setSampleLoading(null)
    }
  }

  async function handleFile(file: File | undefined) {
    if (!file) return
    setError(null)
    setNotice(null)
    try {
      const text = await readTextFile(file)
      if (!text.trim()) {
        setError('That file is empty. Choose a lesson with text in it.')
        return
      }
      if (text.length > meta.input.max_characters) {
        setError(
          `That file is ${formatNumber(text.length)} characters. The limit is ${formatNumber(meta.input.max_characters)}.`,
        )
        return
      }
      const format = detectedFormat(file.name, text)
      setForm({
        text,
        source: file.name,
        title: '',
        subject: '',
        format,
      })
      setValidation(null)
      setFileName(file.name)
      setNotice(`Loaded ${file.name}. Check it before generating.`)
    } catch (cause) {
      setError(messageFor(cause))
    } finally {
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  const characters = form.text.length
  const overLimit = characters > meta.input.max_characters
  const underLimit = characters > 0 && characters < meta.input.min_characters
  const busy = checking || generating

  return (
    <section className="panel composer" aria-labelledby="composer-title">
      <div className="panel-head">
        <div>
          <span className="eyebrow">Source lesson</span>
          <h2 id="composer-title">Paste, upload, or start from a sample</h2>
        </div>
        <span className="panel-badge">
          {form.format === 'json' ? 'JSON lesson' : 'Plain text'}
        </span>
      </div>

      <form
        onSubmit={(event) => {
          event.preventDefault()
          void generateDeck()
        }}
      >
        <div className="field">
          <div className="field-label-row">
            <label htmlFor="lesson-text">Lesson text</label>
            <span
              className={`character-count ${
                overLimit ? 'over' : underLimit ? 'under' : ''
              }`}
            >
              {formatNumber(characters)} / {formatNumber(meta.input.max_characters)}
            </span>
          </div>
          <textarea
            ref={textareaRef}
            id="lesson-text"
            className="lesson-textarea"
            value={form.text}
            onChange={(event) => update('text', event.target.value)}
            placeholder={
              'Paste a lesson, textbook extract, or structured notes. Separate pages with blank lines, or use a JSON lesson with a "pages" list.'
            }
            rows={12}
            aria-describedby="lesson-text-help"
          />
          <p id="lesson-text-help" className="field-help">
            {pluralise(meta.input.min_characters, 'character')} minimum ·{' '}
            {pluralise(meta.input.max_pages, 'page')} maximum · up to{' '}
            {pluralise(meta.generation.max_cards, 'card')} per deck.
          </p>
        </div>

        <div className="composer-actions">
          <button
            type="button"
            className="button button-secondary"
            onClick={() => fileInputRef.current?.click()}
            disabled={busy}
          >
            <FileUp size={16} />
            Choose a file
          </button>
          <input
            ref={fileInputRef}
            id="lesson-file"
            className="visually-hidden"
            type="file"
            accept=".txt,.md,.json,text/plain,application/json"
            onChange={(event) => void handleFile(event.target.files?.[0])}
          />
          <span className="file-note">
            {fileName ? (
              <>
                <CheckCircle2 size={14} aria-hidden="true" /> {fileName}
              </>
            ) : (
              '.txt, .md, or .json · UTF-8'
            )}
          </span>
        </div>

        <details className="source-settings" open={Boolean(form.title || form.subject)}>
          <summary>Source details</summary>
          <div className="field-grid">
            <div className="field">
              <label htmlFor="lesson-source">Source label</label>
              <input
                id="lesson-source"
                value={form.source}
                onChange={(event) => update('source', event.target.value)}
                placeholder="year7_biology.txt"
                maxLength={160}
              />
            </div>
            <div className="field">
              <label htmlFor="lesson-title">Title (optional)</label>
              <input
                id="lesson-title"
                value={form.title}
                onChange={(event) => update('title', event.target.value)}
                placeholder="Extracted from the lesson if blank"
                maxLength={200}
              />
            </div>
            <div className="field">
              <label htmlFor="lesson-subject">Subject (optional)</label>
              <input
                id="lesson-subject"
                value={form.subject}
                onChange={(event) => update('subject', event.target.value)}
                placeholder="Science"
                maxLength={200}
              />
            </div>
            <div className="field">
              <label htmlFor="lesson-format">Format</label>
              <select
                id="lesson-format"
                value={form.format}
                onChange={(event) =>
                  update('format', event.target.value as 'text' | 'json')
                }
              >
                <option value="text">Plain text</option>
                <option value="json">JSON lesson</option>
              </select>
            </div>
          </div>
        </details>

        {error ? (
          <div className="inline-alert" role="alert">
            <AlertTriangle size={18} aria-hidden="true" />
            <div>
              <strong>That lesson cannot be used yet</strong>
              <p>{error}</p>
            </div>
            <button
              type="button"
              className="icon-button"
              aria-label="Dismiss error"
              onClick={() => setError(null)}
            >
              <X size={15} />
            </button>
          </div>
        ) : null}

        {notice && !error ? (
          <div className="inline-note" role="status">
            <CheckCircle2 size={16} aria-hidden="true" />
            <span>{notice}</span>
          </div>
        ) : null}

        {validation ? <ValidationSummary report={validation} /> : null}

        <div className="form-actions">
          <button
            type="button"
            className="button button-secondary"
            onClick={() => void checkLesson()}
            disabled={busy}
          >
            {checking ? (
              <LoaderCircle size={16} className="spin" aria-hidden="true" />
            ) : (
              <ScanText size={16} />
            )}
            {checking ? 'Checking' : 'Check lesson'}
          </button>
          <button type="submit" className="button button-primary" disabled={busy}>
            {generating ? (
              <LoaderCircle size={16} className="spin" aria-hidden="true" />
            ) : (
              <Hammer size={16} />
            )}
            {generating ? 'Forging deck' : 'Forge deck'}
            {!generating ? <ArrowRight size={15} /> : null}
          </button>
        </div>
      </form>

      <div className="sample-rail" aria-labelledby="sample-rail-title">
        <div className="sample-rail-head">
          <div>
            <span className="eyebrow">Try it</span>
            <h3 id="sample-rail-title">Synthetic lesson library</h3>
          </div>
          <span className="muted small">No student data</span>
        </div>
        <div className="sample-grid">
          {meta.lessons.map((lesson) => (
            <button
              key={lesson.id}
              type="button"
              className="sample-card"
              onClick={() => void loadSample(lesson.id)}
              disabled={busy || sampleLoading !== null}
              aria-label={`Load sample: ${lesson.title}`}
            >
              <span className="sample-card-top">
                <strong>{lesson.title}</strong>
                {sampleLoading === lesson.id ? (
                  <LoaderCircle size={15} className="spin" aria-hidden="true" />
                ) : (
                  <ArrowRight size={15} aria-hidden="true" />
                )}
              </span>
              <span className="sample-meta">
                {lesson.subject} · {pluralise(lesson.page_count, 'page')} ·{' '}
                {pluralise(lesson.words, 'word')}
              </span>
              <span className="sample-preview">{lesson.preview}</span>
            </button>
          ))}
        </div>
      </div>
    </section>
  )
}

function ValidationSummary({ report }: { report: ValidationReport }) {
  return (
    <div className="validation-card" role="status" aria-label="Lesson check result">
      <div className="validation-head">
        <div>
          <span className="pill pill-success">
            <CheckCircle2 size={13} aria-hidden="true" />
            Ready to forge
          </span>
          <h3>{report.title}</h3>
          <p>
            {report.subject} · {pluralise(report.page_count, 'page')} ·{' '}
            {pluralise(report.word_count, 'word')} ·{' '}
            {pluralise(report.characters, 'character')}
          </p>
        </div>
      </div>
      <ol className="page-list">
        {report.pages.map((page) => (
          <li key={page.page}>
            <span className="page-number">Page {page.page}</span>
            <span className="page-preview">{page.preview}</span>
            <span className="page-counts">
              {page.words} words · {page.characters} chars
            </span>
          </li>
        ))}
      </ol>
    </div>
  )
}
