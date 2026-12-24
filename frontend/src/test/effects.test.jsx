/**
 * Website effects. jsdom has no matchMedia, canvas or WebGL, so by default these render the still versions;
 * allowMotion() switches the moving versions on. How the effects look is checked by eye in a browser.
 */
import { act, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from '../App.jsx'
import ElasticText from '../effects/ElasticText.jsx'
import HoverIndex from '../effects/HoverIndex.jsx'
import MotionToggle from '../effects/MotionToggle.jsx'
import Rolodex from '../effects/Rolodex.jsx'
import StudentJourney from '../effects/StudentJourney.jsx'
import { MOTION_KEY } from '../effects/useMotion.js'
import XrayCard from '../effects/XrayCard.jsx'

import { renderPage } from './render.jsx'

const root = document.documentElement

function allowMotion() {
  vi.stubGlobal('matchMedia', () => ({ matches: true, addEventListener() {}, removeEventListener() {} }))
  // Reports every element as visible at once
  vi.stubGlobal('IntersectionObserver', class {
    constructor(callback) { this.callback = callback }
    observe() { this.callback([{ isIntersecting: true }]) }
    disconnect() {}
  })
}

afterEach(() => {
  vi.unstubAllGlobals()
  delete root.dataset.motion
})

describe('MotionToggle', () => {
  it('pauses and resumes the effects, and saves the choice', () => {
    allowMotion()
    render(<MotionToggle />)
    fireEvent.click(screen.getByRole('button', { name: 'Pause animations' }))
    expect(root.dataset.motion).toBe('off')
    expect(localStorage.getItem(MOTION_KEY)).toBe('off')
    fireEvent.click(screen.getByRole('button', { name: 'Play animations' }))
    expect(root.dataset.motion).toBe('on')
  })

  it('is hidden when the device asks for reduced motion', () => {
    render(<MotionToggle />)
    expect(screen.queryByRole('button')).toBeNull()
  })
})

describe('Rolodex', () => {
  const setup = () => render(<Rolodex label="Fields" items={['One', 'Two', 'Three', 'Four']} renderItem={(name) => <h3>{name}</h3>} />)
  const front = () => [...document.querySelectorAll('.rolodex > div')].filter((card) => !card.hasAttribute('inert')).map((card) => card.textContent)

  it('turns with the buttons and wraps around; only the front card is active', () => {
    setup()
    expect(front()).toEqual(['One'])
    fireEvent.click(screen.getByRole('button', { name: 'Previous card' }))
    expect(front()).toEqual(['Four'])
    expect(screen.getByText(/4 of 4/)).toBeInTheDocument()
  })

  it('turns with the arrow keys', () => {
    setup()
    const wheel = screen.getByRole('group', { name: /Fields/ })
    fireEvent.keyDown(wheel, { key: 'ArrowDown' })
    fireEvent.keyDown(wheel, { key: 'ArrowRight' })
    expect(front()).toEqual(['Three'])
  })
})

describe('Rolodex dragging', () => {
  const setup = () => {
    render(<Rolodex label="Fields" items={['One', 'Two', 'Three', 'Four']} renderItem={(name) => <h3>{name}</h3>} />)
    const wheel = screen.getByRole('group', { name: /Fields/ })
    wheel.setPointerCapture = vi.fn()
    // jsdom has no layout: give the wheel a box so that y = 235 is its centre
    wheel.getBoundingClientRect = () => ({ top: 0, height: 470 })
    return wheel
  }
  const at = (clientY, buttons = 1) => ({ clientY, buttons, button: 0, pointerId: 1, pointerType: 'mouse' })

  it('follows the pointer, keeps hold of it outside the wheel, and stops on the nearest card', () => {
    const wheel = setup()
    fireEvent.pointerDown(wheel, at(235))
    fireEvent.pointerMove(wheel, at(-240))
    expect(wheel.setPointerCapture).toHaveBeenCalled()
    fireEvent.pointerUp(wheel, at(-240, 0))
    expect(screen.getByText(/3 of 4/)).toBeInTheDocument()
  })

  it('forgets a press that was released elsewhere, so a later release does not turn it', () => {
    const wheel = setup()
    fireEvent.pointerDown(wheel, at(235))
    fireEvent.pointerMove(wheel, at(400, 0))
    fireEvent.pointerUp(wheel, at(460, 0))
    expect(screen.getByText(/1 of 4/)).toBeInTheDocument()
  })
})

describe('text and layers stay accessible', () => {
  it('ElasticText keeps one plain name for the heading while its letters move', () => {
    allowMotion()
    render(<h2><ElasticText>Ready to go?</ElasticText></h2>)
    expect(screen.getByRole('heading', { name: 'Ready to go?' })).toBeInTheDocument()
    expect(document.querySelectorAll('[data-letter]')).toHaveLength(10)
  })

  it('XrayCard shows the hidden layer with a button, not only on hover', () => {
    render(<XrayCard showLabel="Look inside" hideLabel="Close" inside={<p>Reasons</p>}><p>Card</p></XrayCard>)
    expect(screen.getByText('Reasons').parentElement).toHaveAttribute('aria-hidden', 'true')
    fireEvent.click(screen.getByRole('button', { name: 'Look inside' }))
    expect(screen.getByText('Reasons').parentElement).toHaveAttribute('aria-hidden', 'false')
  })

  it('HoverIndex lists every title and text without hovering', () => {
    render(<HoverIndex items={[{ title: 'Search', text: 'Find roles', art: null }, { title: 'Saved', text: 'Keep roles', art: null }]} />)
    expect(screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent)).toEqual(['Search', 'Saved'])
    expect(screen.getByText('Keep roles')).toBeInTheDocument()
  })
})

describe('StudentJourney', () => {
  const journey = <StudentJourney items={[['Build', 'a'], ['Match', 'b']]} fallback={<p>Plain steps</p>} />

  it('shows the plain steps when motion is off', () => {
    render(journey)
    expect(screen.getByText('Plain steps')).toBeInTheDocument()
  })

  it('falls back to the plain steps when the 3D scene cannot start', async () => {
    vi.doMock('../effects/studentScene.js', () => ({ createStudentScene() { throw new Error('no WebGL') } }))
    allowMotion()
    await act(async () => { render(journey) })
    expect(await screen.findByText('Plain steps')).toBeInTheDocument()
    vi.doUnmock('../effects/studentScene.js')
  })
})

describe('pages with motion off', () => {
  it('the landing page has its headings, the three steps and the first field', () => {
    renderPage(<App />, { route: '/' })
    for (const name of ['Your next internship', 'Build your profile', 'Close the gap and apply', 'Web Development', 'Ready to see your matches?']) {
      expect(screen.getByRole('heading', { name })).toBeInTheDocument()
    }
  })

  it.each(['/', '/how-it-works', '/students', '/recruiters', '/about'])('%s says it covers India only and shows no made-up listing', (route) => {
    renderPage(<App />, { route })
    const main = screen.getByRole('main')
    expect(within(main).getByText('Internships in India only')).toBeInTheDocument()
    expect(main.textContent).not.toMatch(/Example Co|Analyst Intern|Sample|synthetic/i)
  })

  it('the about page says that internships outside India are not listed', () => {
    renderPage(<App />, { route: '/about' })
    expect(screen.getByText(/operates in India only/)).toBeInTheDocument()
    expect(screen.getByText(/do not list internships in other countries/)).toBeInTheDocument()
  })

  it('the privacy page lists what is never used as text', () => {
    renderPage(<App />, { route: '/privacy' })
    for (const word of ['Name', 'Gender', 'Religion', 'Caste', 'Photo']) expect(screen.getByText(word).tagName).toBe('S')
  })
})
