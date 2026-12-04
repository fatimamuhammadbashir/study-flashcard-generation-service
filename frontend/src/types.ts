export interface ApiErrorShape {
  error: {
    type: string
    message: string
    field?: string
    details?: unknown
  }
}

export interface Counts {
  saved_decks: number
  failures_logged: number
}

export interface HealthResponse extends Counts {
  status: string
  service: string
  version: string
}

export interface LessonSummary {
  id: string
  filename: string
  title: string
  subject: string
  page_count: number
  characters: number
  words: number
  preview: string
  format: 'text' | 'json'
}

export interface LessonDetail extends LessonSummary {
  text: string
}

export interface Meta {
  service: string
  version: string
  input: {
    min_characters: number
    max_characters: number
    max_pages: number
    allowed_extensions: string[]
  }
  generation: {
    max_cards: number
    max_answer_characters: number
    duplicate_similarity: number
  }
  review: {
    statuses: CardStatus[]
  }
  lessons: LessonSummary[]
  counts: Counts
}

export type QualityStatus = 'pass' | 'needs_attention'
export type CardStatus = 'pending' | 'approved' | 'rejected'

export interface GroundingCheck {
  id: string
  passed: boolean
  detail: string
}

export interface Grounding {
  grounded: boolean
  checks: GroundingCheck[]
  reasons: string[]
}

export interface ReviewEntry {
  action: string
  actor: string
  note: string
  timestamp_utc: string
  revision: number
  [key: string]: unknown
}

export interface Card {
  card_id: string
  question: string
  answer: string
  page: number
  source_excerpt: string
  rule: string
  term: string
  status: CardStatus
  override: boolean
  revision: number
  review_history: ReviewEntry[]
  grounding: Grounding
}

export interface ReviewSummary {
  pending: number
  approved: number
  rejected: number
  overrides: number
}

export interface QualityChecks {
  has_cards: boolean
  all_answers_grounded: boolean
  all_source_pages_present: boolean
  all_source_excerpts_present: boolean
  no_duplicates_in_deck: boolean
  all_approved_cards_grounded: boolean
}

export interface RejectedCandidate {
  candidate_id: string
  page: number
  rule: string
  reasons: string[]
  question?: string
  answer?: string
  source_excerpt?: string
}

export interface DuplicateCandidate {
  candidate_id: string
  duplicate_of: string
  similarity: number
  page?: number
  question?: string
  answer?: string
  rule?: string
  term?: string
  source_excerpt?: string
  reason?: string
}

export interface DeckSummary {
  deck_id: string
  title: string
  subject: string
  source: string
  page_count: number
  created_at: string
  updated_at: string
  quality_status: QualityStatus
  card_count: number
  review_summary: ReviewSummary
  pages_covered: number[]
  candidate_count: number
  rejected_count: number
  duplicate_count: number
}

export interface Deck {
  schema_version: number
  deck_id: string
  created_at: string
  updated_at: string
  lesson: {
    title: string
    subject: string
    source: string
    page_count: number
  }
  cards: Card[]
  rejected_candidates: RejectedCandidate[]
  duplicates: DuplicateCandidate[]
  summary: {
    candidate_count: number
    accepted_count: number
    rejected_count: number
    duplicate_count: number
    pages_covered: number[]
  }
  review_summary: ReviewSummary
  quality_checks: QualityChecks
  quality_status: QualityStatus
  review_history: ReviewEntry[]
}

export interface ValidationReport {
  valid: boolean
  title: string
  subject: string
  page_count: number
  characters: number
  word_count: number
  pages: Array<{
    page: number
    characters: number
    words: number
    preview: string
  }>
  limits: {
    min_characters: number
    max_characters: number
    max_pages: number
  }
}

export interface SavedDeck {
  deck: Deck
  saved: {
    deck_id: string
    path: string
  }
}

export interface FailureRecord {
  timestamp_utc: string
  deck_id: string
  event: 'generation_rejected' | 'duplicate' | 'unsupported_edit' | string
  candidate_id?: string
  page?: number
  rule?: string
  reasons?: string[]
  duplicate_of?: string
  similarity?: number
  card_id?: string
  actor?: string
  overridden?: boolean
}

export interface ExportPayload {
  deck_id: string
  filename: string
  media_type: string
  content: string
  card_count: number
  status: string
  include_overrides: boolean
  quality_status: QualityStatus
  review_summary: ReviewSummary
}

export interface ReviewResponse {
  card: Card
  deck_id: string
  review_summary: ReviewSummary
  quality_status: QualityStatus
  quality_checks: QualityChecks
}

export interface ReviewRequest {
  action: 'approve' | 'reject' | 'edit'
  card_id: string
  question?: string
  answer?: string
  actor: string
  note?: string
  allow_unsupported?: boolean
}

export interface GenerateRequest {
  text: string
  source: string
  format: 'text' | 'json'
  title?: string
  subject?: string
}
