/** Shared factory for vi.mock('…/api/client.js'): keep the real helpers, replace the Axios instance. */
import { vi } from 'vitest'

export async function mockClient(importOriginal) {
  const actual = await importOriginal()
  return {
    ...actual,
    default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn() },
    downloadFile: vi.fn(() => Promise.resolve()),
  }
}

/** Route GET calls by URL prefix: routes = { '/students/me/profile': data, ... } (longest prefix wins). */
export function routeGets(api, routes) {
  api.get.mockImplementation((url) => {
    const key = Object.keys(routes).filter((k) => url.startsWith(k)).sort((a, b) => b.length - a.length)[0]
    if (key === undefined) return Promise.reject({ status: 404, code: 'NOT_FOUND', message: `no mock for ${url}` })
    const value = routes[key]
    return value?.__error ? Promise.reject(value.__error) : Promise.resolve({ data: value })
  })
}

/** Use as a routeGets value to make that GET fail with an API error. */
export const fails = (status, code, message = 'Failed.') => ({ __error: { status, code, message, details: null } })
