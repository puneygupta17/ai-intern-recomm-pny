import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import App from '../App.jsx'
import InternshipMeta from '../components/InternshipMeta.jsx'

import { internshipSummary } from './fixtures.js'
import { renderPage } from './render.jsx'

describe('public multi-page site', () => {
  it.each([
    ['/how-it-works', 'A ranking you can read'],
    ['/students', 'Know where you stand before you apply'],
    ['/recruiters', 'See the best-fit applicants first'],
    ['/about', 'About and frequently asked questions'],
    ['/privacy', 'What we use, and what we never do'],
  ])('%s renders its heading with the public navigation', (route, heading) => {
    renderPage(<App />, { route })
    expect(screen.getByRole('heading', { level: 1, name: heading })).toBeInTheDocument()
    expect(screen.getAllByRole('navigation', { name: 'Main' }).length).toBeGreaterThan(0)
    expect(screen.getByRole('link', { name: 'Sign up' })).toBeInTheDocument()
  })

  it('shows the sidebar shell, not the public header, when signed in', () => {
    renderPage(<App />, { route: '/about', user: { id: 1, role: 'student', full_name: 'Asha Rao' } })
    expect(screen.getByRole('link', { name: 'Recommendations' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Sign up' })).toBeNull()
  })
})

describe('India-only notice', () => {
  it('is in the footer, which no longer mentions demo data', () => {
    renderPage(<App />, { route: '/login' })
    const footer = screen.getByRole('contentinfo')
    expect(footer).toHaveTextContent('Operates in India only.')
    expect(footer).not.toHaveTextContent(/demo data|synthetic/i)
  })
})

describe('footer links', () => {
  it.each(['How it works', 'About & FAQ'])('%s opens at the top, also when it is the current page', async (name) => {
    const scrollTo = vi.spyOn(window, 'scrollTo')
    renderPage(<App />, { route: '/about' })
    expect(scrollTo).not.toHaveBeenCalled()
    await userEvent.click(within(screen.getByRole('contentinfo')).getByRole('link', { name }))
    expect(scrollTo).toHaveBeenCalledWith({ top: 0, behavior: 'instant' })
    scrollTo.mockRestore()
  })
})

describe('imported postings', () => {
  // The placeholder stipend, duration and deadline of the fixture must stay hidden even if the API sends them.
  it.each(['greenhouse', 'lever'])('InternshipMeta hides placeholders of a %s posting', (source) => {
    const { container } = render(<InternshipMeta internship={internshipSummary({ source, city: null, location_text: 'Mysuru, India' })} />)
    expect(container.textContent).toBe('Mysuru, India · Listed on the company’s site')
  })

  it('InternshipMeta credits Himalayas with a link', () => {
    const { container } = render(
      <InternshipMeta internship={internshipSummary({ source: 'himalayas', work_mode: 'remote', city: null, location_text: 'India' })} />,
    )
    expect(container.textContent).toBe('Remote (India) · via Himalayas')
    const link = screen.getByRole('link', { name: 'Himalayas' })
    expect(link).toHaveAttribute('href', 'https://himalayas.app')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
  })

  it('About names every kind of source', () => {
    renderPage(<App />, { route: '/about' })
    expect(screen.getByText(/companies’ public job boards, from the Himalayas remote-job board.*recruiters/)).toBeInTheDocument()
  })
})
