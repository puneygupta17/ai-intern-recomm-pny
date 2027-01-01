/**
 * Two shells. Signed out: a sticky marketing header, the page, and a footer (multi-page public site).
 * Signed in: a sidebar with the role's pages (a slide-over menu below 1024 px, NFR-15) and a top bar.
 */
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate, useNavigationType } from 'react-router'

import MotionToggle from '../effects/MotionToggle.jsx'
import { homeFor, useAuth } from '../hooks/useAuth.js'
import { lockScroll } from '../utils/scrollLock.js'

import Icon from './Icon.jsx'
import IconSwap from './IconSwap.jsx'
import Logo from './Logo.jsx'
import Modal from './Modal.jsx'
import ThemeToggle from './ThemeToggle.jsx'

// [path, text, icon, end?]
const NAV = {
  student: [
    ['/student', 'Dashboard', 'home', true], ['/student/recommendations', 'Recommendations', 'spark'],
    ['/student/internships', 'Search', 'search'], ['/student/saved', 'Saved', 'bookmark'],
    ['/student/applications', 'Applications', 'briefcase'], ['/student/profile', 'Profile', 'user'],
  ],
  recruiter: [
    ['/recruiter', 'My postings', 'briefcase', true], ['/recruiter/internships/new', 'New posting', 'plus'],
    ['/recruiter/profile', 'Company profile', 'building'],
  ],
  admin: [['/admin', 'Admin panel', 'shield', true]],
}
const ROLE_LABEL = { student: 'Student', recruiter: 'Recruiter', admin: 'Administrator' }

const PUBLIC_LINKS = [
  ['/how-it-works', 'How it works'], ['/students', 'For students'], ['/recruiters', 'For recruiters'], ['/about', 'About & FAQ'],
]

/** While a phone menu is open: Escape closes it and focus goes back to the button that opened it. */
function useMenu(lock) {
  const [open, setOpen] = useState(false)
  const button = useRef(null)
  useEffect(() => {
    if (!open) return
    const unlock = lock ? lockScroll() : () => {}
    const onKey = (e) => {
      if (e.key !== 'Escape') return
      setOpen(false)
      button.current?.focus()
    }
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('keydown', onKey)
      unlock()
    }
  }, [open, lock])
  return [open, setOpen, button]
}

function SkipLink() {
  return (
    <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2">
      Skip to content
    </a>
  )
}

/**
 * A followed link opens at the top. Back/Forward and #anchors keep their own position.
 * `everyLink` also counts a link to the page already open; without it, changing a filter does not move the page.
 */
function useScrollToTop(everyLink) {
  const { key, pathname, hash } = useLocation()
  const type = useNavigationType()
  const opened = everyLink ? key : pathname
  const last = useRef(null)
  useLayoutEffect(() => {
    if (last.current === opened) return // `type` alone changes too, from the first load to the first filter
    last.current = opened
    // 'instant' overrides the smooth scrolling set on <html>.
    if (type !== 'POP' && !hash) window.scrollTo({ top: 0, behavior: 'instant' })
  }, [opened, hash, type])
}

function PublicShell() {
  useScrollToTop(true)
  const [open, setOpen, menuButton] = useMenu(false)
  const link = ({ isActive }) =>
    `rounded-md px-3 py-2 pointer-coarse:py-2.5 text-base transition focus-visible:outline-2 focus-visible:outline-indigo-600 ${
      isActive ? 'text-indigo-700' : 'text-slate-700 hover:text-slate-900'}`
  return (
    <div className="flex min-h-screen flex-col">
      <SkipLink />
      <header className="sticky top-0 z-30 bg-surface/80 backdrop-blur-xl backdrop-saturate-150">
        <div className="container-page flex h-18 items-center justify-between gap-4">
          <Link to="/" aria-label="intern&amp;INTERN home" className="tap-area"><Logo large /></Link>
          <nav aria-label="Main" className="hidden items-center gap-1 lg:flex">
            {PUBLIC_LINKS.map(([to, text]) => <NavLink key={to} to={to} className={link}>{text}</NavLink>)}
          </nav>
          <div className="hidden items-center gap-2 lg:flex">
            <MotionToggle className="px-2.5" />
            <ThemeToggle className="px-2.5" />
            <Link to="/login" className="btn px-3 text-base text-slate-700 hover:text-slate-900">Log in</Link>
            <Link to="/register" className="btn-primary px-5 text-base">Sign up</Link>
          </div>
          <div className="flex items-center gap-1 lg:hidden">
            <ThemeToggle className="px-2.5" />
            <button ref={menuButton} type="button" className="btn-secondary px-3.5 py-1.5" aria-expanded={open} aria-controls="mobile-menu" onClick={() => setOpen((o) => !o)}>
              <IconSwap on={open} whenOff={<Icon name="menu" className="h-4 w-4" />} whenOn={<Icon name="close" className="h-4 w-4" />} /> Menu
            </button>
          </div>
        </div>
        {open && (
          <nav id="mobile-menu" aria-label="Main" className="max-h-[calc(100dvh-4.5rem)] overflow-y-auto overscroll-contain border-t border-slate-200 bg-surface px-4 py-3 lg:hidden">
            <div className="flex flex-col gap-1">
              {PUBLIC_LINKS.map(([to, text]) => <NavLink key={to} to={to} className={link} onClick={() => setOpen(false)}>{text}</NavLink>)}
              <MotionToggle showText className="justify-start px-3 text-base" />
              <div className="mt-2 flex gap-2">
                <Link to="/login" className="btn-secondary flex-1" onClick={() => setOpen(false)}>Log in</Link>
                <Link to="/register" className="btn-primary flex-1" onClick={() => setOpen(false)}>Sign up</Link>
              </div>
            </div>
          </nav>
        )}
      </header>
      <main id="main" className="flex-1">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}

function Footer() {
  const cols = [
    ['Product', [['/how-it-works', 'How it works'], ['/students', 'For students'], ['/recruiters', 'For recruiters']]],
    ['Company', [['/about', 'About & FAQ'], ['/privacy', 'Privacy & fairness']]],
    ['Get started', [['/register?role=student', 'Student sign-up'], ['/register?role=recruiter', 'Recruiter sign-up'], ['/login', 'Log in']]],
  ]
  return (
    <footer className="border-t border-slate-300 bg-slate-50">
      <div className="container-page grid grid-cols-2 gap-x-6 gap-y-8 py-12 md:grid-cols-[1.5fr_repeat(3,1fr)] md:gap-10">
        <div className="col-span-2 md:col-span-1">
          <Logo />
          <p className="mt-3 max-w-xs text-xs leading-relaxed text-slate-600">
            Explainable matching for internships in India. Every score comes with its reasons, and nothing about who you are is used to rank you.
          </p>
        </div>
        {cols.map(([title, links]) => (
          <nav key={title} aria-label={title}>
            <h2 className="text-xs font-semibold text-slate-900">{title}</h2>
            <ul className="mt-3 space-y-2 text-xs pointer-coarse:mt-1 pointer-coarse:space-y-0">
              {links.map(([to, text]) => <li key={to}><Link to={to} className="inline-block text-slate-600 hover:text-indigo-700 pointer-coarse:py-3">{text}</Link></li>)}
            </ul>
          </nav>
        ))}
      </div>
      <div className="container-page">
        <p className="border-t border-slate-300 py-5 text-xs text-slate-500">
          © 2026 intern&amp;INTERN · A portfolio project. Operates in India only.
        </p>
      </div>
    </footer>
  )
}

function AppShell({ user, onLogout }) {
  useScrollToTop(false)
  const [open, setOpen, menuButton] = useMenu(true)
  const [confirmLogout, setConfirmLogout] = useState(false)
  const links = NAV[user.role] || []
  const initials = user.full_name.split(/\s+/).map((p) => p[0]).slice(0, 2).join('').toUpperCase()
  const item = ({ isActive }) =>
    `flex items-center gap-3 rounded-md px-3 py-2 text-sm transition pointer-coarse:min-h-11 focus-visible:outline-2 focus-visible:outline-indigo-600 ${
      isActive ? 'bg-nav-on font-medium text-nav-on-text' : 'text-slate-700 hover:bg-slate-100 hover:text-slate-900'}`

  const sidebar = (
    <div className="flex h-full flex-col overflow-y-auto overscroll-contain">
      <div className="flex h-16 shrink-0 items-center px-5">
        <Link to={homeFor(user.role)} aria-label="intern&amp;INTERN home" className="tap-area"><Logo /></Link>
      </div>
      <nav aria-label="Main" className="flex-1 space-y-1 px-3 py-2">
        {links.map(([to, text, icon, end]) => (
          <NavLink key={to} to={to} end={end} className={item} onClick={() => setOpen(false)}>
            <Icon name={icon} className="h-[18px] w-[18px]" />{text}
          </NavLink>
        ))}
      </nav>
      <div className="border-t border-slate-200 p-3">
        <div className="flex items-center gap-3 px-2 py-2">
          <span aria-hidden="true" className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-slate-200 text-xs font-semibold text-slate-700">{initials}</span>
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-slate-900">{user.full_name}</p>
            <p className="text-xs text-slate-500">{ROLE_LABEL[user.role]}</p>
          </div>
        </div>
        <ThemeToggle showText className="mt-1 w-full justify-start gap-3 px-3" />
        <button type="button" className="btn w-full justify-start gap-3 px-3 text-slate-600 hover:bg-slate-100" onClick={() => setConfirmLogout(true)}>
          <Icon name="logout" className="h-[18px] w-[18px]" />Log out
        </button>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen lg:pl-64">
      <SkipLink />
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r border-slate-200 bg-surface lg:block">{sidebar}</aside>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button type="button" aria-label="Close menu" className="absolute inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <aside id="mobile-menu" className="relative h-full w-72 max-w-[85%] bg-surface shadow-lift">{sidebar}</aside>
        </div>
      )}
      <header className="sticky top-0 z-20 flex h-14 items-center justify-between bg-surface/80 px-4 backdrop-blur-xl backdrop-saturate-150 lg:hidden">
        <Link to={homeFor(user.role)} aria-label="intern&amp;INTERN home" className="tap-area"><Logo /></Link>
        <button ref={menuButton} type="button" className="btn-secondary px-3" aria-expanded={open} aria-controls="mobile-menu" onClick={() => setOpen(true)}>
          <Icon name="menu" className="h-4 w-4" /> Menu
        </button>
      </header>
      <main id="main" className="mx-auto max-w-[1400px] px-4 py-6 sm:px-10 sm:py-12">
        <Outlet />
      </main>
      {confirmLogout && (
        <Modal title="Log out?" onClose={() => setConfirmLogout(false)}>
          <p className="text-sm text-slate-700">You will need to log in again to use your account. Unsaved changes on this page will be lost.</p>
          <div className="mt-5 flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setConfirmLogout(false)}>Stay logged in</button>
            <button type="button" className="btn-primary" onClick={onLogout}>Log out</button>
          </div>
        </Modal>
      )}
    </div>
  )
}

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  function onLogout() {
    logout()
    navigate('/login')
  }
  return user ? <AppShell user={user} onLogout={onLogout} /> : <PublicShell />
}
