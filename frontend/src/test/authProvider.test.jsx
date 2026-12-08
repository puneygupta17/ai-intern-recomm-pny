/** AuthProvider (FR-S-02): restore a session from the stored token, and discard the token on logout. */
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import api, { TOKEN_KEY } from '../api/client.js'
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
  it('restores the session from a stored token, and logout discards the token', async () => {
    localStorage.setItem(TOKEN_KEY, 'stored.jwt.token')
    api.get.mockResolvedValue({ data: users.student })
    renderApp()
    expect(await screen.findByText('signed in as s@demo.example')).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledWith('/auth/me')
    await userEvent.click(screen.getByRole('button', { name: 'Log out' }))
    expect(screen.getByText('signed out')).toBeInTheDocument()
    expect(localStorage.getItem(TOKEN_KEY)).toBeNull()
  })

  it('drops a stored token the server no longer accepts', async () => {
    localStorage.setItem(TOKEN_KEY, 'expired.jwt.token')
    api.get.mockRejectedValue({ status: 401, code: 'UNAUTHENTICATED', message: 'Please log in.' })
    renderApp()
    expect(await screen.findByText('signed out')).toBeInTheDocument()
    expect(localStorage.getItem(TOKEN_KEY)).toBeNull()
  })

  it('does not call the server when there is no token, and stores the token after login', async () => {
    api.post.mockResolvedValue({ data: { access_token: 'new.jwt.token', user: users.student } })
    renderApp()
    expect(screen.getByText('signed out')).toBeInTheDocument()
    expect(api.get).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
    await waitFor(() => expect(localStorage.getItem(TOKEN_KEY)).toBe('new.jwt.token'))
    expect(screen.getByText('signed in as s@demo.example')).toBeInTheDocument()
    expect(api.post).toHaveBeenCalledWith('/auth/login', { email: 's@demo.example', password: 'secret-pass' })
  })
})
