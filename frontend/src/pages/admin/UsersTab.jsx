/** FR-A-04: find users by role, status, name or email; deactivate or reactivate. */
import { useState } from 'react'

import api from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import Pagination from '../../components/Pagination.jsx'
import { useSingleFlight } from '../../components/useSingleFlight.js'
import { useApi } from '../../hooks/useApi.js'
import { useAuth } from '../../hooks/useAuth.js'
import { formatDate, label } from '../../utils/format.js'

export default function UsersTab() {
  const { user: me } = useAuth()
  const [filters, setFilters] = useState({ role: '', is_active: '', q: '' })
  const [draft, setDraft] = useState('')
  const [page, setPage] = useState(1)
  const [actionError, setActionError] = useState(null)
  const { data, error, loading, reload, setData } = useApi(
    (signal) => api.get('/admin/users', { params: { role: filters.role || undefined, is_active: filters.is_active || undefined,
      q: filters.q || undefined, page, size: 20 }, signal }).then((r) => r.data),
    [filters, page])

  const update = (patch) => { setFilters((f) => ({ ...f, ...patch })); setPage(1) }

  const [busy, once] = useSingleFlight()

  const setActive = (user, active) =>
    once(async () => {
      setActionError(null)
      try {
        const { data: updated } = await api.patch(`/admin/users/${user.id}`, { is_active: active })
        // With a status filter the user no longer belongs in the list, and the total changes: load it again
        if (filters.is_active) reload()
        else setData((d) => ({ ...d, items: d.items.map((u) => (u.id === user.id ? { ...u, ...updated } : u)) }))
      } catch (err) {
        setActionError(err)
      }
    })

  return (
    <section className="space-y-3" aria-label="Users">
      <form role="search" className="grid grid-cols-2 items-end gap-3 sm:flex sm:flex-wrap" onSubmit={(e) => { e.preventDefault(); update({ q: draft.trim() }) }}>
        <div className="col-span-2 sm:min-w-56 sm:flex-1">
          <label htmlFor="user-q" className="label">Name or email</label>
          <input id="user-q" className="input" value={draft} onChange={(e) => setDraft(e.target.value)} />
        </div>
        <div>
          <label htmlFor="user-role" className="label">Role</label>
          <select id="user-role" className="input" value={filters.role} onChange={(e) => update({ role: e.target.value })}>
            <option value="">All</option>
            {['student', 'recruiter', 'admin'].map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="user-active" className="label">Status</label>
          <select id="user-active" className="input" value={filters.is_active} onChange={(e) => update({ is_active: e.target.value })}>
            <option value="">All</option>
            <option value="true">Active</option>
            <option value="false">Deactivated</option>
          </select>
        </div>
        <button type="submit" className="btn-primary col-span-2">Search</button>
      </form>
      {actionError && <Alert kind="error">{actionError.message}</Alert>}
      {loading && !data && <LoadingState variant="table" />}
      {error && <ErrorState error={error} onRetry={reload} />}
      {data && (data.total === 0 ? <EmptyState title="No users match" /> : (
        <>
          <div className="relative overflow-x-auto rounded-xl bg-surface shadow-card">
            <table role="table" className="table-stack w-full text-sm">
              <caption className="sr-only">Users</caption>
              <thead role="rowgroup" className="text-left text-xs uppercase tracking-wide text-slate-500">
                <tr role="row">
                  <th scope="col" role="columnheader" className="px-4 py-2">User</th>
                  <th scope="col" role="columnheader" className="px-4 py-2">Role</th>
                  <th scope="col" role="columnheader" className="px-4 py-2">Joined</th>
                  <th scope="col" role="columnheader" className="px-4 py-2">Status</th>
                  <th scope="col" role="columnheader" className="px-4 py-2"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody role="rowgroup">
                {data.items.map((u) => (
                  <tr role="row" key={u.id} className="border-t border-slate-100">
                    <td role="cell" className="px-4 py-2"><p className="font-medium">{u.full_name}</p><p className="text-slate-600">{u.email}</p></td>
                    <td role="cell" data-label="Role" className="px-4 py-2">{u.role}{u.approval_status && <span className="text-slate-500"> ({label(u.approval_status).toLowerCase()})</span>}</td>
                    <td role="cell" data-label="Joined" className="px-4 py-2 whitespace-nowrap">{formatDate(u.created_at)}</td>
                    <td role="cell" data-label="Status" className="px-4 py-2">{u.is_active ? 'Active' : 'Deactivated'}</td>
                    <td role="cell" className="px-4 py-2 text-right">
                      {u.id !== me.id && (
                        <button type="button" className="btn-secondary py-1" disabled={busy || loading} onClick={() => setActive(u, !u.is_active)}>
                          {u.is_active ? 'Deactivate' : 'Reactivate'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={data.page} size={data.size} total={data.total} onChange={setPage} />
        </>
      ))}
    </section>
  )
}
