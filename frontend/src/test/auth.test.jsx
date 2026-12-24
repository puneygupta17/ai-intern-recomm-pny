/** Route guard (design §8.1) and the login page (FR-S-02). */
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it, vi } from 'vitest'

import Layout from '../components/Layout.jsx'
import { AuthContext } from '../context/authContext.js'
import Login from '../pages/Login.jsx'
import ProtectedRoute from '../routes/ProtectedRoute.jsx'
import { users } from './fixtures.js'
import { renderPage } from './render.jsx'

function guarded(user, { checking = false, route = '/student/saved' } = {}) {
  render(
    <AuthContext.Provider value={{ user, checking }}>
      <MemoryRouter initialEntries={[route]}>
        <Routes>
          <Route element={<ProtectedRoute roles={['student']} />}>
            <Route path="/student/saved" element={<p>student page</p>} />
          </Route>
          <Route path="/login" element={<p>login page</p>} />
          <Route path="/recruiter" element={<p>recruiter home</p>} />
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  )
}

describe('ProtectedRoute', () => {
  it('shows the page to the right role', () => {
    guarded(users.student)
    expect(screen.getByText('student page')).toBeInTheDocument()
  })

  it('sends a visitor to the login page', () => {
    guarded(null)
    expect(screen.getByText('login page')).toBeInTheDocument()
  })

  it("sends the wrong role to its own home, not the page", () => {
    guarded(users.recruiter)
    expect(screen.getByText('recruiter home')).toBeInTheDocument()
    expect(screen.queryByText('student page')).not.toBeInTheDocument()
  })

  it('waits while a stored session is being checked', () => {
    guarded(null, { checking: true })
    expect(screen.getByRole('status')).toHaveTextContent(/checking your session/i)
  })
})

describe('Login', () => {
  it("shows the server's generic message when login fails", async () => {
    const login = vi.fn().mockRejectedValue({ status: 401, code: 'INVALID_CREDENTIALS', message: 'Invalid email or password.' })
    renderPage(<Login />, { route: '/login', auth: { login } })
    await userEvent.type(screen.getByLabelText('Email'), 'x@demo.example')
    await userEvent.type(screen.getByLabelText('Password'), 'wrong-password')
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password.')
    expect(login).toHaveBeenCalledWith('x@demo.example', 'wrong-password')
  })

  it("goes to the user's home after logging in", async () => {
    const login = vi.fn().mockResolvedValue(users.recruiter)
    renderPage(<Login />, { route: '/login', auth: { login } })
    await userEvent.type(screen.getByLabelText('Email'), 'r@demo.example')
    await userEvent.type(screen.getByLabelText('Password'), 'correct-password')
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
    expect(await screen.findByTestId('location')).toHaveTextContent('/recruiter')
  })

  it('keeps the button disabled until both fields are filled', () => {
    renderPage(<Login />, { route: '/login' })
    expect(screen.getByRole('button', { name: 'Log in' })).toBeDisabled()
  })
})

describe('Log out confirmation', () => {
  it('asks first: cancel and Escape keep the session, confirm ends it', async () => {
    const { auth } = renderPage(<Layout />, { user: users.student, route: '/student' })
    const opener = screen.getByRole('button', { name: 'Log out' })

    await userEvent.click(opener)
    await userEvent.click(screen.getByRole('button', { name: 'Stay logged in' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(opener).toHaveFocus()

    await userEvent.click(opener)
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(auth.logout).not.toHaveBeenCalled()

    await userEvent.click(opener)
    await userEvent.click(within(screen.getByRole('dialog', { name: 'Log out?' })).getByRole('button', { name: 'Log out' }))
    expect(auth.logout).toHaveBeenCalledOnce()
    expect(screen.getByTestId('location')).toHaveTextContent('/login')
  })
})
