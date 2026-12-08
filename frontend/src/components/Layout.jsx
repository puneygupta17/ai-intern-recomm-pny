/** Header with the role's navigation, and the page area. Below 768 px the links fold into a menu (NFR-15). */
import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router'

import { homeFor, useAuth } from '../hooks/useAuth.js'

const NAV = {
  student: [
    ['/student', 'Dashboard', true], ['/student/recommendations', 'Recommendations'], ['/student/internships', 'Search'],
    ['/student/saved', 'Saved'], ['/student/applications', 'Applications'], ['/student/profile', 'Profile'],
  ],
  recruiter: [['/recruiter', 'My postings', true], ['/recruiter/profile', 'Company profile']],
  admin: [['/admin', 'Admin panel', true]],
}

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [menuOpen, setMenuOpen] = useState(false)
  const links = user ? NAV[user.role] : []

  function onLogout() {
    logout()
    navigate('/login')
  }

  const linkClass = ({ isActive }) =>
    `rounded-md px-3 py-2 text-sm font-medium focus-visible:outline-2 focus-visible:outline-indigo-600 ${
      isActive ? 'bg-indigo-50 text-indigo-800' : 'text-slate-700 hover:bg-slate-100'
    }`

  return (
    <div className="min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:px-3 focus:py-2">
        Skip to content
      </a>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3">
          <Link to={user ? homeFor(user.role) : '/'} className="flex items-center gap-2 font-semibold text-slate-900">
            <span className="rounded-md bg-indigo-600 px-2 py-1 text-xs font-bold text-white">IRS</span>
            Internship Recommender
          </Link>
          {user ? (
            <>
              <nav aria-label="Main" className="hidden items-center gap-1 md:flex">
                {links.map(([to, text, end]) => (
                  <NavLink key={to} to={to} end={end} className={linkClass}>
                    {text}
                  </NavLink>
                ))}
              </nav>
              <div className="hidden items-center gap-3 md:flex">
                <span className="text-sm text-slate-600">{user.full_name}</span>
                <button type="button" className="btn-secondary" onClick={onLogout}>
                  Log out
                </button>
              </div>
              <button
                type="button"
                className="btn-secondary md:hidden"
                aria-expanded={menuOpen}
                aria-controls="mobile-menu"
                onClick={() => setMenuOpen((o) => !o)}
              >
                Menu
              </button>
            </>
          ) : (
            <div className="flex gap-2">
              <Link to="/login" className="btn-secondary">Log in</Link>
              <Link to="/register" className="btn-primary">Sign up</Link>
            </div>
          )}
        </div>
        {user && menuOpen && (
          <nav id="mobile-menu" aria-label="Main" className="border-t border-slate-200 px-4 py-2 md:hidden">
            <div className="flex flex-col gap-1">
              {links.map(([to, text, end]) => (
                <NavLink key={to} to={to} end={end} className={linkClass} onClick={() => setMenuOpen(false)}>
                  {text}
                </NavLink>
              ))}
              <button type="button" className="btn-secondary mt-2" onClick={onLogout}>
                Log out ({user.full_name})
              </button>
            </div>
          </nav>
        )}
      </header>
      <main id="main" className="mx-auto max-w-6xl px-4 py-6 sm:py-8">
        <Outlet />
      </main>
    </div>
  )
}
