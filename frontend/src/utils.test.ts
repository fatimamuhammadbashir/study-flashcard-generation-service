import { describe, expect, it } from 'vitest'
import {
  cardStatusLabel,
  cardStatusTone,
  detectedFormat,
  eventLabel,
  formatNumber,
  pluralise,
  qualityCheckLabels,
  qualityLabel,
  qualityTone,
  ruleLabel,
} from './utils'

describe('formatting helpers', () => {
  it('pluralises counts and formats numbers', () => {
    expect(pluralise(1, 'card')).toBe('1 card')
    expect(pluralise(2, 'card')).toBe('2 cards')
    expect(pluralise(2, 'match', 'matches')).toBe('2 matches')
    expect(formatNumber(50000)).toBe('50,000')
  })

  it('labels quality and review states', () => {
    expect(qualityLabel('pass')).toBe('Grounding pass')
    expect(qualityLabel('needs_attention')).toBe('Needs review')
    expect(qualityTone('pass')).toBe('success')
    expect(qualityTone('needs_attention')).toBe('warning')
    expect(cardStatusLabel('pending')).toBe('Pending')
    expect(cardStatusTone('rejected')).toBe('danger')
  })

  it('turns rule and event identifiers into readable labels', () => {
    expect(ruleLabel('definition')).toBe('Definition')
    expect(ruleLabel('cloze')).toBe('Fill the gap')
    expect(ruleLabel('date')).toBe('Date')
    expect(ruleLabel('custom_rule')).toBe('custom rule')
    expect(eventLabel('generation_rejected')).toBe('Candidate rejected')
    expect(eventLabel('unsupported_edit')).toBe('Unsupported edit')
  })

  it('detects JSON lessons from filenames or content', () => {
    expect(detectedFormat('lesson.json', 'anything')).toBe('json')
    expect(detectedFormat('lesson.txt', '{"pages": []}')).toBe('json')
    expect(detectedFormat('lesson.txt', 'Plain lesson text')).toBe('text')
  })

  it('describes all six deck quality checks', () => {
    expect(qualityCheckLabels).toHaveLength(6)
    expect(qualityCheckLabels.map((check) => check.key)).toContain(
      'all_answers_grounded',
    )
  })
})
