import { screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import api from '../api/client.js'
import PerformanceCard from '../pages/admin/PerformanceCard.jsx'
import { users } from './fixtures.js'
import { routeGets } from './mockApi.js'
import { renderPage } from './render.jsx'

vi.mock('../api/client.js', async (importOriginal) => (await import('./mockApi.js')).mockClient(importOriginal))

const row = (route, within) => ({ method: 'GET', route: `/api/v1${route}`, requests: 40, server_errors: 0, p50_ms: 20, p95_ms: 612.4, target_ms: 500, within_target: within })

it('shows the p95 of each endpoint and says in words which are too slow', async () => {
  routeGets(api, { '/admin/performance': { since: '2027-01-01T10:00:00Z', samples_per_route: 500, min_samples: 20,
    routes: [row('/internships', false), row('/skills', true), row('/health', null)] } })
  renderPage(<PerformanceCard />, { user: users.admin })
  expect(await screen.findByRole('row', { name: /GET \/internships 40 0 20 ms 612 ms 500 ms Too slow/ })).toBeInTheDocument()
  expect(screen.getByRole('row', { name: /\/skills.*Within target/ })).toBeInTheDocument()
  expect(screen.getByRole('row', { name: /\/health.*Too few requests/ })).toBeInTheDocument()
})
