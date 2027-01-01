/** Pure helpers: formatting, posting validation, status transitions, profile completeness. */
import { describe, expect, it } from 'vitest'

import { nextStatuses } from '../utils/applications.js'
import { descriptionParts, isHeading } from '../utils/description.js'
import { formatDate, label, listedLocation, location, money, percent } from '../utils/format.js'
import { sourceOf } from '../utils/internships.js'
import { EMPTY_POSTING, fromPosting, toPayload, validatePosting } from '../utils/posting.js'
import { completeness } from '../utils/profile.js'
import { boardUrl, isImported, sourceName } from '../utils/sources.js'
import { internshipSummary, skill } from './fixtures.js'

describe('format', () => {
  it('formats rupees, dates, labels and percentages', () => {
    expect(money(15000)).toBe('₹15,000')
    expect(money(null)).toBe('—')
    expect(formatDate('2027-02-01')).toBe('1 Feb 2027') // a bare date never shifts by a day
    expect(formatDate(null)).toBe('—')
    expect(label('under_review')).toBe('Under review')
    expect(label('unknown_value')).toBe('unknown_value')
    expect(percent(0.725)).toBe('73%')
  })

  it('describes the location by work mode', () => {
    expect(location(internshipSummary())).toBe('Pune')
    expect(location(internshipSummary({ work_mode: 'remote', city: null }))).toBe('Remote (India)')
    expect(location(internshipSummary({ work_mode: 'hybrid' }))).toBe('Pune (hybrid)')
  })

  it('shows the location text of an import without claiming more than it says', () => {
    const at = (over) => location(internshipSummary({ city: null, source: 'greenhouse', ...over }))
    expect(at({ location_text: 'Mysuru, Karnataka, India' })).toBe('Mysuru, Karnataka, India')
    expect(at({ work_mode: 'hybrid', location_text: 'Hybrid - India' })).toBe('Hybrid - India')
    expect(at({ work_mode: 'remote', location_text: 'India' })).toBe('Remote (India)')
    expect(at({ work_mode: 'remote', location_text: 'Remote - India' })).toBe('Remote - India')
    expect(at({ work_mode: 'remote', location_text: null })).toBe('Remote')
    expect(at({ location_text: null })).toBe('Location not listed')
  })

  it('gives the listed location only when it adds to the city name', () => {
    expect(listedLocation(internshipSummary({ location_text: 'Pune; Mumbai' }))).toBe('Pune; Mumbai')
    expect(listedLocation(internshipSummary({ location_text: 'pune' }))).toBeNull()
    expect(listedLocation(internshipSummary({ city: null, location_text: 'India' }))).toBeNull()
    expect(listedLocation(internshipSummary())).toBeNull()
  })
})

describe('import sources', () => {
  it('knows the three import sources and nothing else', () => {
    expect(['greenhouse', 'lever', 'himalayas'].map(sourceName)).toEqual(['Greenhouse', 'Lever', 'Himalayas'])
    for (const other of ['recruiter', 'synthetic', 'toString', undefined, null]) {
      expect(isImported(other)).toBe(false)
      expect(sourceName(other)).toBeNull()
    }
  })

  it('credits only the separate job board', () => {
    expect(['greenhouse', 'lever', 'himalayas', 'recruiter'].map(boardUrl)).toEqual([null, null, 'https://himalayas.app', null])
  })
})

describe('sourceOf', () => {
  it('accepts only the four logged sources', () => {
    expect(sourceOf(new URLSearchParams('source=search'))).toBe('search')
    expect(sourceOf(new URLSearchParams('source=evil'))).toBe('direct')
    expect(sourceOf(new URLSearchParams(''))).toBe('direct')
  })
})

describe('nextStatuses (design §9.4)', () => {
  it('mirrors the recruiter transition table', () => {
    expect(nextStatuses('applied')).toEqual(['under_review', 'rejected'])
    expect(nextStatuses('under_review')).toEqual(['shortlisted', 'rejected'])
    expect(nextStatuses('shortlisted')).toEqual(['selected', 'rejected'])
    for (const terminal of ['selected', 'rejected', 'withdrawn']) expect(nextStatuses(terminal)).toEqual([])
  })
})

describe('validatePosting', () => {
  const valid = {
    ...EMPTY_POSTING, title: 'Data Intern', description: 'x'.repeat(60), category_id: '1', city_id: '2',
    stipend_monthly: '10000', start_date: '2027-03-01', deadline: '2027-02-01', required: [skill(1, 'Python')],
  }

  it('accepts a complete posting', () => {
    expect(validatePosting(valid, '2027-01-10')).toEqual([])
  })

  it('lists every problem in an empty form', () => {
    const problems = validatePosting(EMPTY_POSTING, '2027-01-10')
    expect(problems).toEqual(expect.arrayContaining([
      'Title needs at least 3 characters.', 'Description needs at least 50 characters.', 'Choose a category.',
      'Choose an Indian city (or make the internship remote within India).', 'Add at least one required skill.',
    ]))
  })

  it('checks the date rules (BR: deadline ≤ start, not in the past)', () => {
    expect(validatePosting({ ...valid, deadline: '2027-04-01' }, '2027-01-10')).toContain('The deadline must be on or before the start date.')
    expect(validatePosting({ ...valid, deadline: '2027-01-09' }, '2027-01-10')).toContain('The deadline cannot be in the past.')
    expect(validatePosting({ ...valid, deadline: '2027-01-09' }, null)).toEqual([]) // unchanged deadline on edit
  })

  it('does not need a city for a remote internship, and bounds the CGPA', () => {
    expect(validatePosting({ ...valid, work_mode: 'remote', city_id: '' }, '2027-01-10')).toEqual([])
    expect(validatePosting({ ...valid, min_cgpa: '10.5' }, '2027-01-10')).toContain('Minimum CGPA must be between 0 and 10.')
  })

  it('round-trips between the API shape and the form', () => {
    const payload = toPayload(valid)
    expect(payload).toMatchObject({ category_id: 1, city_id: 2, stipend_monthly: 10000, min_cgpa: null, required_skill_ids: [1] })
    const detail = {
      ...internshipSummary(), description: valid.description, preferred_skills: [], openings: 2, start_date: '2027-03-01',
      min_cgpa: 7.5, eligible_degrees: [{ id: 1, name: 'B.Tech' }], eligible_branches: [], eligible_years: [3, 4],
    }
    expect(fromPosting(detail)).toMatchObject({ category_id: '1', city_id: '2', min_cgpa: '7.5', eligible_degree_ids: [1], eligible_years: [3, 4] })
  })
})

describe('completeness', () => {
  it('counts the five checklist items and names the next one', () => {
    const profile = { completeness: { has_skills: true, has_interests: false, has_education: true }, cgpa: 8, resume: null }
    expect(completeness(profile)).toEqual({ percent: 60, next: 'Choose your interests' })
    const done = { completeness: { has_skills: true, has_interests: true, has_education: true }, cgpa: 8, resume: {} }
    expect(completeness(done)).toEqual({ percent: 100, next: null })
  })
})

describe('description headings', () => {
  it.each(['About the Role', 'Key Responsibilities:', 'What You’ll Do', '🔑 Key Responsibilities', 'REQUIREMENTS', '**What You’ll Do**', 'Why Join Us?'])(
    '%s is a heading', (line) => expect(isHeading(line)).toBe(true))
  it.each(['', 'Good communication skills', 'Location: Noida', 'Experience with Python', 'What you do here matters.', '- Requirements gathering', 'Oct 21, 2024'])(
    '"%s" is not a heading', (line) => expect(isHeading(line)).toBe(false))
  it('keeps every character of the description', () => {
    const text = 'Intro.\n\nRequirements\n\nPython\nBenefits:\nLunch'
    const parts = descriptionParts(text)
    expect(parts.map((p) => p.text).join('')).toBe(text)
    expect(parts.filter((p) => p.heading).map((p) => p.text.trim())).toEqual(['Requirements', 'Benefits:'])
    expect(descriptionParts(null)).toEqual([])
  })
})
