/** Forgot and reset password pages (design §10.2). */
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import api from '../api/client.js'
import ForgotPassword from '../pages/ForgotPassword.jsx'
import Login from '../pages/Login.jsx'
import ResetPassword from '../pages/ResetPassword.jsx'
import { renderPage } from './render.jsx'

// vi.mock is hoisted above the imports, so the factory loads the helper itself.
vi.mock('../api/client.js', async (importOriginal) => (await import('./mockApi.js')).mockClient(importOriginal))

beforeEach(() => vi.clearAllMocks())

describe('login page', () => {
  it('links to the forgot-password page', () => {
    renderPage(<Login />)
    expect(screen.getByRole('link', { name: 'Forgot password?' })).toHaveAttribute('href', '/forgot-password')
  })
})

describe('ForgotPassword', () => {
  it('sends the email and shows the generic confirmation', async () => {
    api.post.mockResolvedValue({ data: { message: 'If an account exists for that email, we have sent a link.' } })
    renderPage(<ForgotPassword />)
    expect(screen.getByRole('button', { name: 'Send reset link' })).toBeDisabled()
    await userEvent.type(screen.getByLabelText('Email'), ' asha@example.com ')
    await userEvent.click(screen.getByRole('button', { name: 'Send reset link' }))
    expect(api.post).toHaveBeenCalledWith('/auth/forgot-password', { email: 'asha@example.com' })
    expect(await screen.findByText(/If an account exists/)).toBeInTheDocument()
  })

  it('shows a server error', async () => {
    api.post.mockRejectedValue({ status: 500, code: 'INTERNAL_ERROR', message: 'Something went wrong.' })
    renderPage(<ForgotPassword />)
    await userEvent.type(screen.getByLabelText('Email'), 'a@example.com')
    await userEvent.click(screen.getByRole('button', { name: 'Send reset link' }))
    expect(await screen.findByText('Something went wrong.')).toBeInTheDocument()
  })
})

describe('ResetPassword', () => {
  const open = () => renderPage(<ResetPassword />, { route: '/reset-password?token=abc123' })

  it('asks for a new link when the token is missing', () => {
    renderPage(<ResetPassword />, { route: '/reset-password' })
    expect(screen.getByRole('link', { name: 'Request a reset link' })).toHaveAttribute('href', '/forgot-password')
  })

  it('keeps the button off until the password is long enough and confirmed', async () => {
    open()
    const submit = screen.getByRole('button', { name: 'Change password' })
    await userEvent.type(screen.getByLabelText('New password'), 'short')
    expect(screen.getByText('At least 8 characters.')).toBeInTheDocument()
    await userEvent.clear(screen.getByLabelText('New password'))
    await userEvent.type(screen.getByLabelText('New password'), 'long-enough-1')
    await userEvent.type(screen.getByLabelText('Confirm new password'), 'different-1')
    expect(screen.getByText('The passwords don’t match.')).toBeInTheDocument()
    expect(submit).toBeDisabled()
  })

  it('sends the token and the new password, then offers to log in', async () => {
    api.post.mockResolvedValue({ data: { message: 'ok' } })
    open()
    await userEvent.type(screen.getByLabelText('New password'), 'long-enough-1')
    await userEvent.type(screen.getByLabelText('Confirm new password'), 'long-enough-1')
    await userEvent.click(screen.getByRole('button', { name: 'Change password' }))
    expect(api.post).toHaveBeenCalledWith('/auth/reset-password', { token: 'abc123', password: 'long-enough-1' })
    expect(await screen.findByText('Your password has been changed. You can log in now.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Log in' })).toHaveAttribute('href', '/login')
  })

  it('explains an expired link and offers a new one', async () => {
    api.post.mockRejectedValue({ status: 400, code: 'INVALID_RESET_TOKEN', message: 'This reset link is invalid or has expired.' })
    open()
    await userEvent.type(screen.getByLabelText('New password'), 'long-enough-1')
    await userEvent.type(screen.getByLabelText('Confirm new password'), 'long-enough-1')
    await userEvent.click(screen.getByRole('button', { name: 'Change password' }))
    expect(await screen.findByText(/invalid or has expired/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Request a new link' })).toBeInTheDocument()
  })
})
