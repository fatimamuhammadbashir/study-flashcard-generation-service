import type {
  CardStatus,
  FailureRecord,
  QualityChecks,
  QualityStatus,
} from './types'

export function formatTimestamp(value: string | null | undefined): string {
  if (!value) return 'Not recorded'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return 'Unknown date'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  }).format(date)
}

export function pluralise(
  count: number,
  singular: string,
  plural?: string,
): string {
  return `${count.toLocaleString()} ${count === 1 ? singular : (plural ?? `${singular}s`)}`
}

export function formatNumber(value: number): string {
  return value.toLocaleString()
}

export function qualityLabel(value: QualityStatus): string {
  return value === 'pass' ? 'Grounding pass' : 'Needs review'
}

export function qualityTone(value: QualityStatus): 'success' | 'warning' {
  return value === 'pass' ? 'success' : 'warning'
}

export function cardStatusLabel(value: CardStatus): string {
  if (value === 'approved') return 'Approved'
  if (value === 'rejected') return 'Rejected'
  return 'Pending'
}

export function cardStatusTone(
  value: CardStatus,
): 'success' | 'danger' | 'neutral' {
  if (value === 'approved') return 'success'
  if (value === 'rejected') return 'danger'
  return 'neutral'
}

export function ruleLabel(rule: string): string {
  const labels: Record<string, string> = {
    definition: 'Definition',
    cloze: 'Fill the gap',
    date: 'Date',
    list: 'List',
  }
  return labels[rule] ?? rule.replace(/_/g, ' ')
}

export function eventLabel(event: FailureRecord['event']): string {
  const labels: Record<string, string> = {
    generation_rejected: 'Candidate rejected',
    duplicate: 'Duplicate skipped',
    unsupported_edit: 'Unsupported edit',
  }
  return labels[event] ?? event.replace(/_/g, ' ')
}

export const qualityCheckLabels: Array<{
  key: keyof QualityChecks
  label: string
  help: string
}> = [
  {
    key: 'has_cards',
    label: 'At least one card',
    help: 'The lesson produced a usable deck.',
  },
  {
    key: 'all_answers_grounded',
    label: 'Every answer is grounded',
    help: 'Each answer appears in the lesson and on its cited page.',
  },
  {
    key: 'all_source_pages_present',
    label: 'Every card cites a page',
    help: 'Cards cannot be saved without a source page.',
  },
  {
    key: 'all_source_excerpts_present',
    label: 'Every card quotes its source',
    help: 'Teachers can inspect the exact sentence behind each card.',
  },
  {
    key: 'no_duplicates_in_deck',
    label: 'No duplicate cards',
    help: 'Near-identical questions were removed at generation time.',
  },
  {
    key: 'all_approved_cards_grounded',
    label: 'Approved cards stay grounded',
    help: 'An override is flagged and excluded from default exports.',
  },
]

export function detectedFormat(filename: string, text: string): 'text' | 'json' {
  if (filename.toLowerCase().endsWith('.json')) return 'json'
  return text.trimStart().startsWith('{') ? 'json' : 'text'
}

export function readTextFile(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result ?? ''))
    reader.onerror = () =>
      reject(new Error('That file could not be read. Try a plain UTF-8 file.'))
    reader.readAsText(file)
  })
}

export function downloadText(
  filename: string,
  content: string,
  type = 'text/plain;charset=utf-8',
): void {
  const blob = new Blob([content], { type })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

export async function copyText(text: string): Promise<boolean> {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text)
      return true
    } catch {
      // Fall back to the selection-based copy path below.
    }
  }

  let field: HTMLTextAreaElement | null = null
  try {
    field = document.createElement('textarea')
    field.value = text
    field.setAttribute('readonly', '')
    field.style.position = 'fixed'
    field.style.top = '0'
    field.style.left = '-9999px'
    field.style.opacity = '0'
    document.body.appendChild(field)
    field.focus()
    field.select()
    return document.execCommand('copy')
  } catch {
    return false
  } finally {
    field?.remove()
  }
}

export function shortId(value: string, length = 22): string {
  if (value.length <= length) return value
  return `${value.slice(0, length)}…`
}
