import type {
  Card,
  Deck,
  DeckSummary,
  FailureRecord,
  HealthResponse,
  LessonDetail,
  Meta,
  SavedDeck,
  ValidationReport,
} from '../types'

export const healthFixture: HealthResponse = {
  status: 'ok',
  service: 'study-flashcard-generation',
  version: '1.0.0',
  saved_decks: 2,
  failures_logged: 3,
}

export const lessonFixture: LessonDetail = {
  id: 'ancient_egypt',
  filename: 'ancient_egypt.txt',
  title: 'Ancient Egypt',
  subject: 'History',
  page_count: 2,
  characters: 394,
  words: 71,
  preview:
    'The Nile is the longest river in Africa. Ancient Egypt was located along the Nile.',
  format: 'text',
  text: 'Ancient Egypt\n--- Page 1 ---\nThe Nile is the longest river in Africa.\nAncient Egypt was located along the Nile.\n--- Page 2 ---\nThe Battle of the Nile took place in 1798.',
}

export const metaFixture: Meta = {
  service: 'study-flashcard-generation',
  version: '1.0.0',
  input: {
    min_characters: 100,
    max_characters: 50000,
    max_pages: 30,
    allowed_extensions: ['.json', '.txt', '.md'],
  },
  generation: {
    max_cards: 30,
    max_answer_characters: 300,
    duplicate_similarity: 0.82,
  },
  review: {
    statuses: ['pending', 'approved', 'rejected'],
  },
  lessons: [
    {
      id: 'ancient_egypt',
      filename: 'ancient_egypt.txt',
      title: 'Ancient Egypt',
      subject: 'History',
      page_count: 2,
      characters: 394,
      words: 71,
      preview:
        'The Nile is the longest river in Africa. Ancient Egypt was located along the Nile.',
      format: 'text',
    },
    {
      id: 'photosynthesis',
      filename: 'photosynthesis.json',
      title: 'Photosynthesis',
      subject: 'Science',
      page_count: 3,
      characters: 518,
      words: 81,
      preview:
        'Photosynthesis is the process by which green plants make food using sunlight.',
      format: 'json',
    },
  ],
  counts: {
    saved_decks: 2,
    failures_logged: 3,
  },
}

export const validationFixture: ValidationReport = {
  valid: true,
  title: 'Ancient Egypt',
  subject: 'History',
  page_count: 2,
  characters: 394,
  word_count: 71,
  pages: [
    {
      page: 1,
      characters: 207,
      words: 38,
      preview: 'The Nile is the longest river in Africa.',
    },
    {
      page: 2,
      characters: 187,
      words: 33,
      preview: 'The Battle of the Nile took place in 1798.',
    },
  ],
  limits: {
    min_characters: 100,
    max_characters: 50000,
    max_pages: 30,
  },
}

const groundedChecks = [
  {
    id: 'answer_present',
    passed: true,
    detail: 'Answer is present.',
  },
  {
    id: 'answer_in_lesson',
    passed: true,
    detail: 'Answer appears in the lesson.',
  },
  {
    id: 'answer_on_page',
    passed: true,
    detail: 'Answer appears on the cited page.',
  },
]

export function cardFixture(overrides: Partial<Card> = {}): Card {
  return {
    card_id: 'FC-001',
    question: 'What is the Nile?',
    answer: 'the longest river in Africa',
    page: 1,
    source_excerpt: 'The Nile is the longest river in Africa.',
    rule: 'definition',
    term: 'The Nile',
    status: 'pending',
    override: false,
    revision: 0,
    review_history: [],
    grounding: {
      grounded: true,
      checks: groundedChecks,
      reasons: [],
    },
    ...overrides,
  }
}

export const cardsFixture: Card[] = [
  cardFixture({
    card_id: 'FC-001',
    status: 'approved',
    review_history: [
      {
        action: 'approve',
        actor: 'Teacher',
        note: '',
        timestamp_utc: '2026-12-04T06:55:00Z',
        revision: 0,
      },
    ],
  }),
  cardFixture({
    card_id: 'FC-002',
    question: 'When did the Battle of the Nile take place?',
    answer: '1798',
    page: 2,
    source_excerpt: 'The Battle of the Nile took place in 1798.',
    rule: 'date',
    term: 'The Battle of the Nile',
  }),
  cardFixture({
    card_id: 'FC-003',
    question: 'Fill in the blank: Ancient _____ was located along the Nile.',
    answer: 'Egypt',
    status: 'rejected',
    rule: 'cloze',
    term: 'Egypt',
  }),
]

export const deckFixture: Deck = {
  schema_version: 1,
  deck_id: 'DECK-20261204-065251-25CF66',
  created_at: '2026-12-04T06:52:51Z',
  updated_at: '2026-12-04T06:55:00Z',
  lesson: {
    title: 'Ancient Egypt',
    subject: 'History',
    source: 'ancient_egypt.txt',
    page_count: 2,
  },
  cards: cardsFixture,
  rejected_candidates: [
    {
      candidate_id: 'CAND-004',
      page: 1,
      rule: 'cloze',
      reasons: ['Answer is too generic.'],
      question: 'Fill in the blank: It was located along the _____.',
    },
  ],
  duplicates: [
    {
      candidate_id: 'CAND-005',
      duplicate_of: 'FC-001',
      similarity: 0.94,
    },
  ],
  summary: {
    candidate_count: 5,
    accepted_count: 3,
    rejected_count: 1,
    duplicate_count: 1,
    pages_covered: [1, 2],
  },
  review_summary: {
    pending: 1,
    approved: 1,
    rejected: 1,
    overrides: 0,
  },
  quality_checks: {
    has_cards: true,
    all_answers_grounded: true,
    all_source_pages_present: true,
    all_source_excerpts_present: true,
    no_duplicates_in_deck: true,
    all_approved_cards_grounded: true,
  },
  quality_status: 'pass',
  review_history: [],
}

export const deckSummaryFixture: DeckSummary = {
  deck_id: deckFixture.deck_id,
  title: deckFixture.lesson.title,
  subject: deckFixture.lesson.subject,
  source: deckFixture.lesson.source,
  page_count: 2,
  created_at: deckFixture.created_at,
  updated_at: deckFixture.updated_at,
  quality_status: 'pass',
  card_count: 3,
  review_summary: deckFixture.review_summary,
  pages_covered: [1, 2],
  candidate_count: 5,
  rejected_count: 1,
  duplicate_count: 1,
}

export const savedDeckFixture: SavedDeck = {
  deck: deckFixture,
  saved: {
    deck_id: deckFixture.deck_id,
    path: `decks/${deckFixture.deck_id}.json`,
  },
}

export const failureFixture: FailureRecord = {
  timestamp_utc: '2026-12-04T06:52:51Z',
  deck_id: deckFixture.deck_id,
  event: 'generation_rejected',
  candidate_id: 'CAND-004',
  page: 1,
  rule: 'cloze',
  reasons: ['Answer is too generic.'],
}

export const failuresFixture: FailureRecord[] = [
  failureFixture,
  {
    timestamp_utc: '2026-12-04T06:53:00Z',
    deck_id: deckFixture.deck_id,
    event: 'duplicate',
    candidate_id: 'CAND-005',
    duplicate_of: 'FC-001',
    similarity: 0.94,
  },
  {
    timestamp_utc: '2026-12-04T06:54:00Z',
    deck_id: deckFixture.deck_id,
    event: 'unsupported_edit',
    card_id: 'FC-003',
    actor: 'Teacher',
    overridden: false,
    reasons: ['Answer does not appear on the cited page.'],
  },
]
