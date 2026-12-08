/** Render a page inside a router and a fixed auth state (no network, no token). */
import { render } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router'
import { vi } from 'vitest'

import { AuthContext } from '../context/authContext.js'

function WhereAmI() {
  const location = useLocation()
  return <p data-testid="location">{location.pathname + location.search}</p>
}

export function renderPage(element, { user = null, checking = false, route = '/', path = '*', auth = {} } = {}) {
  const value = { user, checking, login: vi.fn(), register: vi.fn(), logout: vi.fn(), refreshUser: vi.fn(), ...auth }
  const result = render(
    <AuthContext.Provider value={value}>
      <MemoryRouter initialEntries={[route]}>
        <Routes>
          <Route path={path} element={element} />
          <Route path="*" element={null} />
        </Routes>
        <WhereAmI />
      </MemoryRouter>
    </AuthContext.Provider>,
  )
  return { ...result, auth: value }
}
