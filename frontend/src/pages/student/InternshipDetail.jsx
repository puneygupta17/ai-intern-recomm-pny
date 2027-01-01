/**
 * Wireframe §8.7 (FR-S-09, FR-S-14): details, eligibility, skill gap, score breakdown, apply.
 * Save and Apply stay at the bottom of the window. Apply opens a dialog first, because an application cannot be repeated.
 */
import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router'

import api from '../../api/client.js'
import Alert from '../../components/Alert.jsx'
import BoardLink from '../../components/BoardLink.jsx'
import ErrorState from '../../components/ErrorState.jsx'
import Icon from '../../components/Icon.jsx'
import InternshipMeta from '../../components/InternshipMeta.jsx'
import LoadingState from '../../components/LoadingState.jsx'
import Modal from '../../components/Modal.jsx'
import RollingNumber from '../../components/RollingNumber.jsx'
import SaveButton from '../../components/SaveButton.jsx'
import ScoreBreakdown from '../../components/ScoreBreakdown.jsx'
import SkillChips from '../../components/SkillChips.jsx'
import { useApi } from '../../hooks/useApi.js'
import { descriptionParts } from '../../utils/description.js'
import { formatDate, listedLocation } from '../../utils/format.js'
import { setSaved, sourceOf } from '../../utils/internships.js'
import { boardUrl, isImported, sourceName } from '../../utils/sources.js'

export default function InternshipDetail() {
  const { id } = useParams()
  const [params] = useSearchParams()
  const source = sourceOf(params)
  const navigate = useNavigate()
  const location = useLocation()
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState(null)
  const [applied, setApplied] = useState(false)
  const [writing, setWriting] = useState(false) // the dialog with the cover note is open
  const trackLink = useRef(null)
  // The Apply button that opened the dialog is gone now, so the focus goes to what took its place
  useEffect(() => { if (applied) trackLink.current?.focus() }, [applied])

  const { data, error, loading, reload, setData } = useApi(async (signal) => {
    const [detail, gap] = await Promise.all([
      api.get(`/internships/${id}`, { params: { source }, signal }),
      api.get(`/internships/${id}/skill-gap`, { signal }),
    ])
    return { ...detail.data, gap: gap.data }
  }, [id, source])

  if (loading) return <LoadingState variant="overview" heading />
  if (error) {
    return error.status === 404
      ? <ErrorState title="Internship not found" error={{ message: 'It may have been removed or is not published.' }} />
      : <ErrorState error={error} onRetry={reload} />
  }

  const i = data
  const e = i.explanation
  const canApply = i.eligibility.eligible && !i.applied
  const imported = isImported(i.source)
  const onBoard = Boolean(boardUrl(i.source)) // listed on a separate job board, not on the company's own site
  // An imported posting with no rules does not mean "open to all": the source board just doesn't list them.
  const unlisted = imported && !i.eligible_degrees.length && !i.eligible_branches.length
    && !i.eligible_years.length && i.min_cgpa == null

  async function toggleSave() {
    setActionError(null)
    const saved = !i.saved
    try {
      await setSaved(i.id, saved, source)
      setData((d) => ({ ...d, saved }))
    } catch (err) {
      setActionError(err)
    }
  }

  function goBack() {
    // On a direct link there is no earlier page of this site: "Back" would leave it. The router numbers
    // its history entries (`idx`); without that number, the first entry has the key 'default'.
    const earlier = (window.history.state?.idx ?? (location.key === 'default' ? 0 : 1)) > 0
    if (earlier) navigate(-1)
    else navigate('/student/internships')
  }

  async function apply(event) {
    event.preventDefault()
    setBusy(true)
    setActionError(null)
    try {
      const { data: application } = await api.post(`/internships/${i.id}/applications`, { cover_note: note.trim() || null }, { params: { source } })
      setData((d) => ({ ...d, applied: true, application_id: application.id,
        eligibility: { eligible: false, reasons: [{ rule: 'APPLIED', message: 'You have already applied.' }] } }))
      setApplied(true)
      setWriting(false)
    } catch (err) {
      setActionError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <button type="button" className="btn-link" onClick={goBack}>← Back</button>
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="page-title">{i.title}</h1>
          <p className="font-medium text-slate-700">{i.company.name} · {i.category.name}</p>
          <InternshipMeta internship={i} />
          {listedLocation(i) && <p className="text-sm text-slate-600">Location as listed: {listedLocation(i)}</p>}
          {!imported && i.start_date && (
            <p className="text-sm text-slate-600">
              Starts {formatDate(i.start_date)} · {i.openings} opening{i.openings === 1 ? '' : 's'}
            </p>
          )}
        </div>
        {e && (
          <p className="rounded-full bg-indigo-50 px-4 py-1.5 font-semibold text-indigo-800">
            <RollingNumber text={`${Math.round(Object.values(e.contributions).reduce((a, b) => a + b, 0) * 100)}% match`} />
          </p>
        )}
      </header>

      {i.eligibility.eligible && unlisted ? (
        <Alert kind="info">Eligibility not listed, check {onBoard ? `the listing on ${sourceName(i.source)}` : 'the company’s page'}.</Alert>
      ) : i.eligibility.eligible ? (
        <Alert kind="success">✓ You meet the eligibility requirements.</Alert>
      ) : i.applied ? (
        <Alert kind="info">✓ You have applied.</Alert>
      ) : (
        <Alert kind="warning">
          ✗ Not eligible: {i.eligibility.reasons.map((r) => r.message).join(' ')} Applying is disabled.
        </Alert>
      )}

      {!e && i.eligibility.eligible && (
        <Alert kind="info">
          <Link to="/student/profile" className="tap-area font-medium underline">Complete your profile</Link> with skills or interests to see your match score.
        </Alert>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <section className="card lg:col-span-2" aria-labelledby="about">
          <h2 id="about" className="section-title">About the role</h2>
          <p className="mt-2 whitespace-pre-line text-sm leading-6 text-slate-800">
            {descriptionParts(i.description).map((p, n) => (p.heading ? <strong key={n} className="font-bold text-slate-900">{p.text}</strong> : p.text))}
          </p>
          <h3 className="mt-5 text-sm font-semibold">Eligibility</h3>
          {unlisted ? (
            <p className="mt-1 text-sm text-slate-700">Not listed for this posting.</p>
          ) : (
            <ul className="mt-1 list-disc pl-5 text-sm text-slate-700">
              <li>Degrees: {i.eligible_degrees.length ? i.eligible_degrees.map((d) => d.name).join(', ') : 'any'}</li>
              <li>Branches: {i.eligible_branches.length ? i.eligible_branches.map((b) => b.name).join(', ') : 'any'}</li>
              <li>Years of study: {i.eligible_years.length ? i.eligible_years.join(', ') : 'any'}</li>
              <li>Minimum CGPA: {i.min_cgpa ?? 'none'}</li>
            </ul>
          )}
        </section>

        <aside className="space-y-6">
          <section className="card" aria-labelledby="gap">
            <h2 id="gap" className="section-title">Your skill gap</h2>
            <h3 className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-500">Required</h3>
            <div className="mt-1 space-y-1.5">
              <SkillChips skills={i.gap.matched_required} variant="have" label="Required skills you have" />
              <SkillChips skills={i.gap.missing_required} variant="missing" label="Required skills you are missing" />
            </div>
            {(i.gap.matched_preferred.length > 0 || i.gap.missing_preferred.length > 0) && (
              <>
                <h3 className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-500">Preferred</h3>
                <div className="mt-1 space-y-1.5">
                  <SkillChips skills={i.gap.matched_preferred} variant="have" label="Preferred skills you have" />
                  <SkillChips skills={i.gap.missing_preferred} variant="missing" label="Preferred skills you are missing" />
                </div>
              </>
            )}
            {i.gap.missing_required.length + i.gap.missing_preferred.length === 0 && (
              <p className="mt-2 text-sm text-green-700">You have every listed skill.</p>
            )}
          </section>
          {e && (
            <section className="card" aria-labelledby="breakdown">
              <h2 id="breakdown" className="section-title">Score breakdown</h2>
              <ul className="mt-2 list-disc space-y-0.5 pl-5 text-sm text-slate-700">
                {e.reasons.map((r) => <li key={r.component}>{r.text}</li>)}
              </ul>
              <div className="mt-3">
                <ScoreBreakdown score={Object.values(e.contributions).reduce((a, b) => a + b, 0)}
                  contributions={e.contributions} components={e.components} weights={e.weights} showTable />
              </div>
            </section>
          )}
        </aside>
      </div>

      {imported && (
        <section className="card" aria-labelledby="apply-title">
          <h2 id="apply-title" className="section-title">How to apply</h2>
          <p className="mt-2 text-sm text-slate-700">
            {onBoard
              ? <>This internship by {i.company.name} is listed on <BoardLink source={i.source} />, a remote-job board, so you apply there.</>
              : <>This internship is listed from {i.company.name}’s own careers site, so you apply there.</>}
            {' '}Matching and the skill gap above still apply.
          </p>
        </section>
      )}

      <section className="action-bar space-y-3" aria-label="Save or apply">
        {actionError && !writing && <Alert kind="error">{actionError.message}</Alert>}
        <div className="flex flex-wrap items-center justify-end gap-2">
          {applied ? (
            <p role="status" className="flex min-w-0 items-center gap-2 font-medium max-sm:w-full sm:mr-auto">
              <span className="pulse-once shrink-0 rounded-full bg-green-100 p-1.5 text-green-800"><Icon name="check" className="h-4 w-4" /></span>
              Application sent.
            </p>
          ) : (
            <p className="mr-auto min-w-0 flex-1 truncate font-medium max-sm:hidden" aria-hidden="true">{i.title}</p>
          )}
          <SaveButton saved={i.saved} onToggle={toggleSave} />
          {imported ? (
            <a href={i.external_url} target="_blank" rel="noopener noreferrer" className="btn-primary min-w-0 text-center wrap-anywhere max-sm:flex-1">
              Apply on {onBoard ? sourceName(i.source) : `${i.company.name}’s site`} ↗
            </a>
          ) : i.applied ? (
            <Link ref={trackLink} to="/student/applications" className="btn-primary max-sm:flex-1">Track your application</Link>
          ) : (
            <button type="button" className="btn-primary max-sm:flex-1 sm:px-8" disabled={!canApply}
              onClick={() => { setActionError(null); setWriting(true) }}>Apply</button>
          )}
        </div>
      </section>

      {writing && (
        <Modal title={`Apply to ${i.company.name}`} onClose={() => setWriting(false)}>
          <form onSubmit={apply} className="space-y-4">
            <p className="font-medium">{i.title}</p>
            <div>
              <label htmlFor="cover-note" className="label">Cover note (optional)</label>
              <textarea id="cover-note" className="input" rows={5} maxLength={1000} readOnly={busy}
                value={note} onChange={(ev) => setNote(ev.target.value)} aria-describedby="note-count" />
              <p id="note-count" className="mt-1 text-right text-xs text-slate-500">{note.length}/1000</p>
            </div>
            <p className="text-sm text-slate-600">You can apply to an internship once, even if you withdraw later.</p>
            {actionError && <Alert kind="error">{actionError.message}</Alert>}
            <button type="submit" className="btn-primary btn-lg w-full" disabled={busy}>{busy ? 'Sending…' : 'Send application'}</button>
          </form>
        </Modal>
      )}
    </div>
  )
}
