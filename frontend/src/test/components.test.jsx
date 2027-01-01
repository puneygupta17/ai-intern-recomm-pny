/** Shared components: score breakdown, recommendation card, skill picker, modal. */
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Link, MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import api from '../api/client.js'
import Layout from '../components/Layout.jsx'
import LoadingState from '../components/LoadingState.jsx'
import Modal from '../components/Modal.jsx'
import PasswordInput from '../components/PasswordInput.jsx'
import RecommendationCard from '../components/RecommendationCard.jsx'
import SaveButton from '../components/SaveButton.jsx'
import ScoreBreakdown from '../components/ScoreBreakdown.jsx'
import SkillPicker from '../components/SkillPicker.jsx'
import { AuthContext } from '../context/authContext.js'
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
    render(<MemoryRouter><RecommendationCard best item={recommendation()} onToggleSave={vi.fn()} onDismiss={vi.fn()} /></MemoryRouter>)
    expect(screen.getByText('72% match')).toBeInTheDocument()
    expect(screen.getByText('You have 1 of 2 required skills.')).toBeInTheDocument()
    expect(screen.getByRole('list', { name: 'Skills you are missing' })).toHaveTextContent('SQL')
    expect(screen.getByRole('link', { name: 'Backend Intern' })).toHaveAttribute('href', '/student/internships/7?source=recommendation')
  })

  it('opens only the best match; another card grows to show its details', async () => {
    render(<MemoryRouter><RecommendationCard item={recommendation()} onToggleSave={vi.fn()} onDismiss={vi.fn()} /></MemoryRouter>)
    expect(screen.queryByText('Best match')).toBeNull()
    expect(screen.queryByRole('list', { name: 'Skills you are missing' })).toBeNull()
    const more = screen.getByRole('button', { name: 'Skills and reasons for Backend Intern' })
    expect(more).toHaveAttribute('aria-expanded', 'false')
    await userEvent.click(more)
    expect(screen.getByRole('list', { name: 'Skills you are missing' })).toHaveTextContent('SQL')
    expect(more).toHaveAttribute('aria-expanded', 'true')
  })

  it('shows Saved at once, and goes back when the request ends without saving', async () => {
    let finish
    const onToggle = vi.fn(() => new Promise((resolve) => { finish = resolve }))
    render(<SaveButton saved={false} onToggle={onToggle} />)
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(screen.getByRole('button', { name: 'Saved' })).toHaveAttribute('aria-pressed', 'true')
    await act(async () => finish())
    expect(screen.getByRole('button', { name: 'Save' })).toHaveAttribute('aria-pressed', 'false')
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

  describe('as a sheet on a phone', () => {
    beforeEach(() => { window.matchMedia = () => ({ matches: true }) })
    afterEach(() => { delete window.matchMedia })

    const drag = (distance) => {
      const onClose = vi.fn()
      render(<Modal title="Apply" onClose={onClose}><input aria-label="Note" /></Modal>)
      const header = screen.getByRole('heading', { name: 'Apply' }).parentElement
      const at = (type, clientY) => fireEvent(header, Object.assign(new MouseEvent(type, { bubbles: true, clientY }), { pointerId: 1, isPrimary: true }))
      at('pointerdown', 100)
      at('pointermove', 100 + distance)
      const moved = screen.getByRole('dialog').parentElement.style.translate
      at('pointerup', 100 + distance)
      return { onClose, moved }
    }

    it('closes when its header is dragged down', () => {
      const { onClose, moved } = drag(150)
      expect(moved).toBe('0px 150px')
      expect(onClose).toHaveBeenCalledOnce()
    })

    it('gives only a little when pulled up, and stays open', () => {
      const { onClose, moved } = drag(-480)
      const shift = parseFloat(moved.split(' ')[1])
      expect(shift).toBeLessThan(-20)
      expect(shift).toBeGreaterThan(-48)
      expect(onClose).not.toHaveBeenCalled()
      expect(screen.getByRole('dialog').parentElement.style.translate).toBe('')
    })

    it('does not open the keyboard: the text field is not focused', () => {
      drag(0)
      expect(screen.getByRole('dialog')).toHaveFocus()
    })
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

describe('Layout', () => {
  it('opens a followed link at the top, but a changed filter keeps the place', async () => {
    const scrollTo = vi.spyOn(window, 'scrollTo')
    render(
      <AuthContext.Provider value={{ user: { role: 'student', full_name: 'Asha Rao' }, logout: vi.fn() }}>
        <MemoryRouter initialEntries={['/student/internships']}>
          <Routes><Route element={<Layout />}>
            <Route path="/student/internships" element={<Link to="?sort=deadline">Sort</Link>} />
            <Route path="/student/saved" element={<h1>Saved page</h1>} />
          </Route></Routes>
        </MemoryRouter>
      </AuthContext.Provider>,
    )
    await userEvent.click(screen.getByRole('link', { name: 'Sort' }))
    const forFilter = scrollTo.mock.calls.length
    await userEvent.click(screen.getByRole('link', { name: 'Saved' }))
    expect(screen.getByRole('heading', { name: 'Saved page' })).toBeInTheDocument()
    expect(forFilter).toBe(0)
    expect(scrollTo).toHaveBeenCalledWith({ top: 0, behavior: 'instant' })
  })
})
