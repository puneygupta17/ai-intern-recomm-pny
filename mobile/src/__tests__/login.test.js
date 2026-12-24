/** The login screen with the real AuthProvider; only the API calls are replaced. */
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native'
import { Text } from 'react-native'

import api from '../api/client'
import { clearSession, getRefreshToken } from '../api/session'
import Login from '../app/(auth)/login'
import { SlowNote } from '../components/ui'
import { AuthProvider, NOT_STUDENT, useAuth } from '../context/AuthContext'

jest.mock('expo-router', () => ({ router: { push: jest.fn() } }))

const session = (role) => ({ data: { access_token: 'a', refresh_token: 'r', user: { id: 1, full_name: 'Asha', role } } })

function Who() {
  const { user } = useAuth()
  return <Text>{user ? `in: ${user.full_name}` : 'out'}</Text>
}

async function logIn() {
  await render(<AuthProvider><Who /><Login /></AuthProvider>)
  await fireEvent.changeText(screen.getByLabelText('Email'), ' asha@example.com ')
  await fireEvent.changeText(screen.getByLabelText('Password'), 'secret-pass')
  await fireEvent.press(screen.getByRole('button', { name: 'Log in' }))
}

beforeEach(() => clearSession())
afterEach(() => jest.restoreAllMocks())

test('the button is disabled until both fields are filled', async () => {
  await render(<AuthProvider><Login /></AuthProvider>)
  expect(screen.getByRole('button', { name: 'Log in' })).toBeDisabled()
})

test('a student is logged in and the refresh token is stored', async () => {
  const post = jest.spyOn(api, 'post').mockResolvedValue(session('student'))
  await logIn()
  expect(await screen.findByText('in: Asha')).toBeOnTheScreen()
  expect(post).toHaveBeenCalledWith('/auth/login', { email: 'asha@example.com', password: 'secret-pass', remember: true })
  expect(await getRefreshToken()).toBe('r')
})

test('a recruiter is refused and their new session is ended', async () => {
  const post = jest.spyOn(api, 'post').mockResolvedValue(session('recruiter'))
  await logIn()
  expect(await screen.findByText(NOT_STUDENT)).toBeOnTheScreen()
  expect(screen.getByText('out')).toBeOnTheScreen()
  expect(post).toHaveBeenCalledWith('/auth/logout', { refresh_token: 'r' })
  expect(await getRefreshToken()).toBeNull()
})

test('a wrong password shows the message from the server', async () => {
  jest.spyOn(api, 'post').mockRejectedValue({ status: 401, message: 'Incorrect email or password.' })
  await logIn()
  await waitFor(() => expect(screen.getByText('Incorrect email or password.')).toBeOnTheScreen())
})

test('a slow server is explained after 6 seconds, and the note goes away with the answer', async () => {
  jest.useFakeTimers()
  try {
    await render(<SlowNote waiting />)
    expect(screen.queryByText(/Waking up the server/)).toBeNull()
    await act(async () => { jest.advanceTimersByTime(6500) })
    expect(screen.getByText(/Waking up the server/)).toBeTruthy()
    await screen.rerender(<SlowNote waiting={false} />)
    expect(screen.queryByText(/Waking up the server/)).toBeNull()
  } finally {
    jest.useRealTimers()
  }
})
