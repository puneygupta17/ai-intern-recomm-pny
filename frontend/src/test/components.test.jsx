/** Shared components: score breakdown, recommendation card, skill picker, modal. */
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import api from '../api/client.js'
import LoadingState from '../components/LoadingState.jsx'
import Modal from '../components/Modal.jsx'
import PasswordInput from '../components/PasswordInput.jsx'
import RecommendationCard from '../components/RecommendationCard.jsx'
import ScoreBreakdown from '../components/ScoreBreakdown.jsx'
import SkillPicker from '../components/SkillPicker.jsx'
import { page, recommendation, skill } from './fixtures.js'

// vi.mock is hoisted above the imports, so the factory loads the helper itself.
vi.mock('../api/client.js', async (importOriginal) => (await import('./mockApi.js')).mockClient(importOriginal))

beforeEach(() => vi.clearAllMocks())

describe('ScoreBreakdown', () => {
  const rec = recommendation()

  it('describes the bar in text for screen readers (NFR-16)', () => {
    render(<ScoreBreakdown score={0.62} contributions={rec.explanation.contributions} />)
    expect(screen.getByRole('img')).toHaveAccessibleName('Match score 62%: Skill match 0.30, Profile similarity 0.32')
  })

  it('shows value, weight and contribution per component, and n/a for one not computed', () => {
    const e = rec.explanation
    render(<ScoreBreakdown score={0.62} contributions={e.contributions} components={e.components} weights={e.weights} showTable />)
    const row = screen.getByRole('row', { name: /Similar students/ })
    expect(row).toHaveTextContent('n/a')
    expect(screen.getByRole('row', { name: /Skill match/ })).toHaveTextContent('0.500.600.30')
    expect(screen.getByRole('row', { name: /Total/ })).toHaveTextContent('0.62')
  })
})

describe('RecommendationCard', () => {
  it('shows the score, reasons and skills, and links with source=recommendation', () => {
    render(<MemoryRouter><RecommendationCard item={recommendation()} onToggleSave={vi.fn()} onDismiss={vi.fn()} /></MemoryRouter>)
    expect(screen.getByText('72% match')).toBeInTheDocument()
    expect(screen.getByText('You have 1 of 2 required skills.')).toBeInTheDocument()
    expect(screen.getByRole('list', { name: 'Skills you are missing' })).toHaveTextContent('SQL')
    expect(screen.getByRole('link', { name: 'Backend Intern' })).toHaveAttribute('href', '/student/internships/7?source=recommendation')
  })

  it('calls save and dismiss with the item', async () => {
    const item = recommendation()
    const onToggleSave = vi.fn()
    const onDismiss = vi.fn()
    render(<MemoryRouter><RecommendationCard item={item} onToggleSave={onToggleSave} onDismiss={onDismiss} /></MemoryRouter>)
    await userEvent.click(screen.getByRole('button', { name: /save/i }))
    await userEvent.click(screen.getByRole('button', { name: 'Not interested' }))
    expect(onToggleSave).toHaveBeenCalledWith(item)
    expect(onDismiss).toHaveBeenCalledWith(item)
  })
})

describe('SkillPicker', () => {
  it('searches the dictionary, hides chosen skills and picks with the keyboard', async () => {
    api.get.mockResolvedValue({ data: page([skill(1, 'Python'), skill(9, 'PyTorch')]) })
    const onAdd = vi.fn()
    render(<SkillPicker label="Add a skill" selected={[skill(1, 'Python')]} onAdd={onAdd} onRemove={vi.fn()} />)
    await userEvent.type(screen.getByRole('combobox', { name: 'Add a skill' }), 'py')
    const options = await screen.findAllByRole('option')
    expect(options.map((o) => o.textContent)).toEqual(['PyTorch tool'])
    await userEvent.keyboard('{Enter}')
    expect(onAdd).toHaveBeenCalledWith(skill(9, 'PyTorch'))
    expect(api.get).toHaveBeenCalledWith('/skills', expect.objectContaining({ params: { q: 'py', size: 8 } }))
  })

  it('waits for a pause in typing and does not keep re-fetching', async () => {
    api.get.mockResolvedValue({ data: page([skill(9, 'PyTorch')]) })
    render(<SkillPicker label="Add a skill" selected={[]} exclude={[]} onAdd={vi.fn()} onRemove={vi.fn()} />)
    await userEvent.type(screen.getByRole('combobox'), 'pyt')
    await screen.findByRole('option')
    await new Promise((r) => setTimeout(r, 500))
    expect(api.get).toHaveBeenCalledTimes(1)
  })

  it('removes a chosen skill', async () => {
    const onRemove = vi.fn()
    render(<SkillPicker label="Required" selected={[skill(2, 'SQL')]} onAdd={vi.fn()} onRemove={onRemove} />)
    await userEvent.click(screen.getByRole('button', { name: 'Remove SQL' }))
    expect(onRemove).toHaveBeenCalledWith(skill(2, 'SQL'))
  })
})

describe('Modal', () => {
  it('is a labelled dialog that closes on Escape', async () => {
    const onClose = vi.fn()
    render(<Modal title="Delete your resume?" onClose={onClose}><button type="button">Delete</button></Modal>)
    expect(screen.getByRole('dialog', { name: 'Delete your resume?' })).toBeInTheDocument()
    await userEvent.keyboard('{Escape}')
    await waitFor(() => expect(onClose).toHaveBeenCalled())
  })
})

describe('LoadingState', () => {
  it.each(['cards', 'rows', 'table', 'overview', 'stats', 'form', 'text'])(
    'draws the %s placeholder, announces only the label and has no spinner', (variant) => {
      const { container } = render(<LoadingState variant={variant} label="Finding matches…" heading />)
      expect(screen.getByRole('status')).toHaveTextContent(/^Finding matches…$/)
      expect(container.querySelector('[aria-hidden="true"] .skeleton')).toBeInTheDocument()
      expect(container.querySelector('.animate-spin')).toBeNull()
    })
})

describe('PasswordInput', () => {
  it('is hidden at first; the eye button shows and hides the text without submitting the form', async () => {
    const onSubmit = vi.fn((e) => e.preventDefault())
    render(<form onSubmit={onSubmit}><label htmlFor="pw">Password</label><PasswordInput id="pw" /></form>)
    const field = screen.getByLabelText('Password')
    await userEvent.type(field, 'secret-123')
    expect(field).toHaveAttribute('type', 'password')

    await userEvent.click(screen.getByRole('button', { name: 'Show password' }))
    expect(field).toHaveAttribute('type', 'text')
    expect(field).toHaveValue('secret-123')

    await userEvent.click(screen.getByRole('button', { name: 'Hide password' }))
    expect(field).toHaveAttribute('type', 'password')
    expect(onSubmit).not.toHaveBeenCalled()
  })
})
