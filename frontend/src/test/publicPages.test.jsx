import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import App from '../App.jsx'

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

describe('imported postings', () => {
  it('InternshipMeta leaves out placeholders and says where it is listed', async () => {
    const { default: InternshipMeta } = await import('../components/InternshipMeta.jsx')
    const { render } = await import('@testing-library/react')
    const { container } = render(
      <InternshipMeta internship={{ work_mode: 'onsite', city: null, location_text: 'Toronto', stipend_monthly: null,
        duration_months: null, deadline: null, external_url: 'https://x.example/1' }} />,
    )
    expect(container.textContent).toBe('Toronto · Listed on the company’s site')
  })
})
