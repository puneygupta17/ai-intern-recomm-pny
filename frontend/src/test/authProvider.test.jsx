/** AuthProvider (FR-S-02): restore a session, and end it on the server at logout. */
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import api, { LOGOUT_PENDING, SESSION_KEY } from '../api/client.js'
import { AuthProvider } from '../context/AuthContext.jsx'
import { useAuth } from '../hooks/useAuth.js'
import { users } from './fixtures.js'

// vi.mock is hoisted above the imports, so the factory loads the helper itself.
vi.mock('../api/client.js', async (importOriginal) => (await import('./mockApi.js')).mockClient(importOriginal))

beforeEach(() => vi.clearAllMocks())

function WhoAmI() {
  const { user, checking, logout, login } = useAuth()
  if (checking) return <p>checking</p>
  return (
    <div>
      <p>{user ? `signed in as ${user.email}` : 'signed out'}</p>
      <button type="button" onClick={logout}>Log out</button>
      <button type="button" onClick={() => login('s@demo.example', 'secret-pass')}>Log in</button>
    </div>
  )
}

const renderApp = () => render(<AuthProvider><WhoAmI /></AuthProvider>)

describe('AuthProvider', () => {
  it('restores an earlier session, and logout asks the server to remove the cookie', async () => {
    localStorage.setItem(SESSION_KEY, 'earlier')
    api.get.mockResolvedValue({ data: users.student })
    renderApp()
    expect(await screen.findByText('signed in as s@demo.example')).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledWith('/auth/me')
    await userEvent.click(screen.getByRole('button', { name: 'Log out' }))
    expect(screen.getByText('signed out')).toBeInTheDocument()
    expect(api.post).toHaveBeenCalledWith('/auth/logout')
    await waitFor(() => expect(localStorage.getItem(SESSION_KEY)).toBeNull())
  })

  it('drops a session the server no longer accepts', async () => {
    localStorage.setItem(SESSION_KEY, 'expired')
    api.get.mockRejectedValue({ status: 401, code: 'UNAUTHENTICATED', message: 'Please log in.' })
    renderApp()
    expect(await screen.findByText('signed out')).toBeInTheDocument()
    expect(localStorage.getItem(SESSION_KEY)).toBeNull()
  })

  it('does not call the server without a session, and never stores the token', async () => {
    api.post.mockResolvedValue({ data: { access_token: 'new.jwt.token', user: users.student } })
    renderApp()
    expect(screen.getByText('signed out')).toBeInTheDocument()
    expect(api.get).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
    await waitFor(() => expect(localStorage.getItem(SESSION_KEY)).toBeTruthy())
    expect(JSON.stringify(localStorage)).not.toContain('new.jwt.token')
    expect(screen.getByText('signed in as s@demo.example')).toBeInTheDocument()
    expect(api.post).toHaveBeenCalledWith('/auth/login', { email: 's@demo.example', password: 'secret-pass' })
  })

  it('asks again at the next visit when the logout did not reach the server', async () => {
    localStorage.setItem(SESSION_KEY, 'earlier')
    api.get.mockResolvedValue({ data: users.student })
    api.post.mockRejectedValueOnce({ status: 0, code: 'NETWORK_ERROR' })
    const { unmount } = renderApp()
    await userEvent.click(await screen.findByRole('button', { name: 'Log out' }))
    expect(localStorage.getItem(SESSION_KEY)).toBe(LOGOUT_PENDING)
    unmount()
    api.get.mockClear()
    api.post.mockResolvedValue({})
    renderApp()
    expect(screen.getByText('signed out')).toBeInTheDocument()
    await waitFor(() => expect(localStorage.getItem(SESSION_KEY)).toBeNull())
    expect(api.post).toHaveBeenCalledTimes(2)
    expect(api.get).not.toHaveBeenCalled()
  })

  it('a new login waits for the logout before it, whose answer would remove the new cookie', async () => {
    localStorage.setItem(SESSION_KEY, 'earlier')
    api.get.mockResolvedValue({ data: users.student })
    let confirm
    api.post.mockReturnValueOnce(new Promise((resolve) => { confirm = resolve }))
      .mockResolvedValueOnce({ data: { access_token: null, user: users.student } })
    renderApp()
    await userEvent.click(await screen.findByRole('button', { name: 'Log out' }))
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
    expect(api.post).toHaveBeenCalledTimes(1)
    confirm({})
    expect(await screen.findByText('signed in as s@demo.example')).toBeInTheDocument()
    expect(localStorage.getItem(SESSION_KEY)).not.toBe(LOGOUT_PENDING)
  })
})
