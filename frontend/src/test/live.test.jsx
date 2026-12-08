// @vitest-environment-options {"url": "http://localhost:5173/"}
/**
 * Live smoke test: the real App, real AuthProvider and real Axios against a running backend seeded with
 * the SYNTHETIC demo data (scripts/seed.py). Skipped unless LIVE_API=1. It changes nothing a user entered, but
 * opening pages logs views and recommendation lists, as any visit does.
 *
 *   LIVE_API=1 DEMO_PASSWORD=… ADMIN_PASSWORD=… npx vitest run src/test/live.test.jsx
 */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'

import App from '../App.jsx'
import { AuthProvider } from '../context/AuthContext.jsx'

const LIVE = process.env.LIVE_API === '1'
const WAIT = { timeout: 15000 }

async function logIn(email, password) {
  render(
    <MemoryRouter initialEntries={['/login']}>
      <AuthProvider><App /></AuthProvider>
    </MemoryRouter>,
  )
  await userEvent.type(screen.getByLabelText('Email'), email)
  await userEvent.type(screen.getByLabelText('Password'), password)
  await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
}

const mainNav = () => screen.getAllByRole('navigation', { name: 'Main' })[0]

describe.skipIf(!LIVE)('live backend', () => {
  it('student: dashboard → recommendations → detail with score breakdown', async () => {
    await logIn('student001@demo.example', process.env.DEMO_PASSWORD)
    expect(await screen.findByRole('heading', { name: /^Welcome,/ }, WAIT)).toBeInTheDocument()
    await userEvent.click(within(mainNav()).getByRole('link', { name: 'Recommendations' }))
    const cards = await screen.findAllByRole('article', {}, WAIT)
    expect(cards.length).toBeGreaterThan(0)
    expect(within(cards[0]).getByText(/% match$/)).toBeInTheDocument()
    await userEvent.click(within(cards[0]).getByRole('link', { name: 'View and apply' }))
    expect(await screen.findByRole('table', { name: 'Score breakdown' }, WAIT)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Your skill gap' })).toBeInTheDocument()
  }, 30000)

  it('recruiter: postings table with applicant counts', async () => {
    await logIn('recruiter01@demo.example', process.env.DEMO_PASSWORD)
    expect(await screen.findByRole('heading', { name: 'My postings' }, WAIT)).toBeInTheDocument()
    expect(await screen.findByRole('table', { name: 'Your internship postings' }, WAIT)).toBeInTheDocument()
  }, 30000)

  it('admin: analytics counts', async () => {
    await logIn('admin@demo.example', process.env.ADMIN_PASSWORD)
    await userEvent.click(await screen.findByRole('tab', { name: 'Analytics' }, WAIT))
    expect(await screen.findByRole('region', { name: 'Users by role' }, WAIT)).toHaveTextContent(/Student\s*100/i)
  }, 30000)
})
