// QA dashboard page. The HTTP API is described in qa/CONTRACT.md.
// All data is inserted as text (textContent / append), never as HTML.

const ACTIVE_POLL_MS = 1000
const IDLE_POLL_MS = 5000
const MAX_LOG_CHARS = 300000
const TREND_RUNS = 12
const VIEWS = ['suites', 'failures', 'testcases', 'history', 'open-items']

// Every status has a symbol and a word, so colour is never the only sign.
const STATUS = {
  passed: { icon: '✓', word: 'Passed', tone: 'good' },
  failed: { icon: '✕', word: 'Failed', tone: 'bad' },
  error: { icon: '!', word: 'Did not finish', tone: 'bad' },
  cancelled: { icon: '⊘', word: 'Cancelled', tone: 'warn' },
  skipped: { icon: '–', word: 'Skipped', tone: 'warn' },
  not_run: { icon: '○', word: 'Not run yet', tone: 'none' },
  manual: { icon: '✎', word: 'Manual', tone: 'none' },
  queued: { icon: '…', word: 'Waiting', tone: 'busy' },
  running: { icon: '▸', word: 'Running', tone: 'busy' },
}

let suites = []                         // from /api/overview; each has "result" (without tests) or null
let runState = { active: false, suites: {} }
let loaded = false
let view = 'suites'
let openSuite = null                    // id of the suite whose details are shown
let testcases = []
const rows = new Map()                  // suite id -> the elements of its row
const results = new Map()               // suite id -> full result file
const log = { suite: null, run: null, offset: 0, busy: false }

const $ = (id) => document.getElementById(id)

/* ---------- small helpers ---------- */

/** Create an element: el('p', {class: 'note'}, 'text', childElement). Strings become text nodes. */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag)
  for (const [key, value] of Object.entries(props)) {
    if (value === null || value === undefined || value === false) continue
    if (key.startsWith('on')) node.addEventListener(key.slice(2), value)
    else node.setAttribute(key, value === true ? '' : value)
  }
  node.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false))
  return node
}

/** Change text only when it is different, so screen readers do not repeat it at every poll. */
function setText(node, text) {
  if (node.textContent !== text) node.textContent = text
}

const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`
const countsOf = (result) => ({ total: 0, passed: 0, failed: 0, skipped: 0, ...(result?.counts ?? {}) })
const suiteName = (id) => suites.find((s) => s.id === id)?.name ?? id
const stateOf = (id) => runState.suites?.[id]?.state ?? 'idle'
const isBusy = (id) => stateOf(id) !== 'idle'

function duration(seconds) {
  if (seconds === null || seconds === undefined) return '–'
  if (seconds < 10) return `${seconds.toFixed(1)} s`
  if (seconds < 60) return `${Math.round(seconds)} s`
  const s = Math.round(seconds)
  return `${Math.floor(s / 60)} min ${s % 60} s`
}

function fullTime(iso) {
  return new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}

function ago(iso) {
  const minutes = Math.floor((Date.now() - new Date(iso)) / 60000)
  if (minutes < 1) return 'just now'
  if (minutes < 60) return `${minutes} min ago`
  if (minutes < 24 * 60) return `${Math.floor(minutes / 60)} h ago`
  return fullTime(iso)
}

function badge(status) {
  const s = STATUS[status] ?? { icon: '?', word: status, tone: 'none' }
  return el('span', { class: `badge ${s.tone}` }, el('span', { class: 'icon', 'aria-hidden': 'true' }, s.icon), s.word)
}

function empty(title, text) {
  return el('div', { class: 'empty' }, el('p', { class: 'empty-title' }, title), text && el('p', {}, text))
}

/* ---------- server ---------- */

async function api(path, options) {
  let response
  try {
    response = await fetch(`/api/${path}`, { cache: 'no-store', ...options })
  } catch {
    throw Object.assign(new Error('The dashboard server is not answering.'), { offline: true })
  }
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    throw Object.assign(new Error(body?.error?.message ?? `The server answered ${response.status}.`), { status: response.status })
  }
  return body
}

function showOffline(error) {
  $('offline').hidden = !error
  if (error) setText($('offline-text'), `${error.message} Start it with “python qa/run.py”. This page keeps trying.`)
}

function showProblem(text) {
  $('problem').hidden = !text
  setText($('problem-text'), text ?? '')
}

/** POST /api/run or /api/cancel. An empty list means every suite. */
async function send(action, ids, button) {
  button.disabled = true
  try {
    const next = await api(action, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-QA-Dashboard': '1' },
      body: JSON.stringify({ suites: ids }),
    })
    showProblem(null)
    await applyState(next)
  } catch (error) {
    showProblem(`${action === 'run' ? 'The run did not start' : 'The run was not cancelled'}: ${error.message}`)
  } finally {
    button.disabled = false
    schedulePoll()
  }
}

/** The second click of a double-click is ignored: it would cancel the run that the first one started. */
const once = (handler) => (event) => { if (event.detail < 2) handler(event) }

async function loadOverview() {
  const overview = await api('overview')
  suites = overview.suites
  runState = overview.state
  loaded = true
}

/** Take a new run state. When a suite has just finished, its results and the open view are read again. */
async function applyState(next) {
  const finished = suites.filter((s) => isBusy(s.id) && (next.suites?.[s.id]?.state ?? 'idle') === 'idle')
  runState = next
  if (finished.length) {
    finished.forEach((s) => results.delete(s.id))
    await loadOverview()
    await loadView()
  }
  render()
}

let timer = null
let polling = false

function schedulePoll() {
  clearTimeout(timer)
  timer = setTimeout(poll, runState.active ? ACTIVE_POLL_MS : IDLE_POLL_MS)
}

async function poll() {
  if (polling) return
  polling = true
  try {
    if (!loaded || !$('offline').hidden) {   // first load, or back after an interruption: read everything
      await loadOverview()
      results.clear()
      await loadView()
      render()
    } else {
      await applyState(await api('state'))
    }
    await readLog()
    showOffline(null)
  } catch (error) {
    showOffline(error)
    if (!loaded) {
      setText($('overall'), 'No data yet')
      setText($('overall-note'), 'The test results appear here when the server answers.')
    }
  } finally {
    polling = false
    schedulePoll()
  }
}

/** The full result file of a suite, kept until the suite runs again. */
async function fullResult(id) {
  if (!results.has(id)) {
    try {
      results.set(id, await api(`results/${encodeURIComponent(id)}`))
    } catch (error) {
      if (error.status !== 404) throw error
      results.set(id, null)
    }
  }
  return results.get(id)
}

/* ---------- header ---------- */

function overall() {
  const states = suites.map((s) => stateOf(s.id))
  const running = states.filter((s) => s === 'running').length
  const queued = states.filter((s) => s === 'queued').length
  const withStatus = (status) => suites.filter((s) => s.result?.status === status)
  const notRun = suites.filter((s) => !s.result).length
  const failedTests = suites.reduce((n, s) => n + countsOf(s.result).failed, 0)
  const failedSuites = suites.filter((s) => s.result?.status === 'failed' || countsOf(s.result).failed > 0).length
  const unfinished = withStatus('error').length + withStatus('cancelled').length

  const gaps = []
  if (unfinished) gaps.push(`${plural(unfinished, 'suite')} did not finish`)
  if (notRun) gaps.push(`${plural(notRun, 'suite')} not run yet`)

  if (running || queued) {
    const parts = []
    if (running) parts.push(`${running} running`)
    if (queued) parts.push(`${queued} waiting`)
    const names = suites.filter((s) => stateOf(s.id) === 'running').map((s) => s.name).join(', ')
    return { tone: 'busy', icon: '▸', title: `Tests in progress: ${parts.join(', ')}`, note: names && `Now: ${names}` }
  }
  if (!suites.length) return { tone: 'none', icon: '○', title: 'No suites found', note: 'qa/suites.json is empty.' }
  if (notRun === suites.length) {
    return { tone: 'none', icon: '○', title: 'Nothing has been run yet', note: 'Run all suites, or start one from the list below.' }
  }
  if (failedSuites) {
    return { tone: 'bad', icon: '✕', title: `${plural(failedTests, 'test')} failing in ${plural(failedSuites, 'suite')}`,
      note: gaps.length ? `Also: ${gaps.join(', ')}.` : 'Every suite has a finished run.' }
  }
  if (unfinished) return { tone: 'warn', icon: '!', title: gaps[0], note: `No failing tests in the other runs.${notRun ? ` ${gaps.at(-1)}.` : ''}` }
  if (notRun) return { tone: 'warn', icon: '○', title: `No failures so far, ${gaps[0]}`, note: 'The picture is not complete until every suite has run.' }
  return { tone: 'good', icon: '✓', title: `All ${suites.length} suites passed`, note: 'In the latest run of each suite.' }
}

function renderHeader() {
  const o = overall()
  const title = $('overall')
  if (title.dataset.text !== o.title) {
    title.dataset.text = o.title
    title.className = o.tone
    title.replaceChildren(el('span', { class: 'icon', 'aria-hidden': 'true' }, o.icon), el('span', {}, o.title))
  }
  setText($('overall-note'), o.note ?? '')
  document.title = `${o.icon} ${o.title} · QA dashboard`

  const allBusy = suites.length > 0 && suites.every((s) => isBusy(s.id))
  $('run-all').disabled = !suites.length || allBusy
  $('cancel-all').hidden = !runState.active

  const failed = suites.reduce((n, s) => n + countsOf(s.result).failed, 0)
  setText($('failure-count'), failed ? ` (${failed})` : '')
}

/* ---------- suites view ---------- */

function renderTotals() {
  const done = suites.filter((s) => s.result)
  const sum = (key) => done.reduce((n, s) => n + countsOf(s.result)[key], 0)
  const last = done.map((s) => s.result.started_at).filter(Boolean).sort().at(-1)
  const value = (key) => (done.length ? String(sum(key)) : '–')
  const items = [
    ['Tests', value('total'), `from ${done.length} of ${suites.length} suites`],
    ['Passed', value('passed'), ''],
    ['Failed', value('failed'), '', done.length && sum('failed') ? 'bad' : ''],
    ['Skipped', value('skipped'), ''],
    ['Last run', last ? ago(last) : 'Never', last ? fullTime(last) : ''],
  ]
  $('totals').replaceChildren(...items.map(([label, text, hint, tone]) =>
    el('div', {}, el('dt', {}, label), el('dd', { class: tone || null }, text), hint && el('dd', { class: 'hint' }, hint))))
}

/** Rows are built once and then updated in place, so focus, scroll and filters survive every poll. */
function buildSuites() {
  rows.clear()
  const groups = [...new Set(suites.map((s) => s.group))]
  $('suite-groups').replaceChildren(...groups.map((group) =>
    el('section', { class: 'group' }, el('h2', {}, group),
      el('ul', { class: 'card' }, suites.filter((s) => s.group === group).map(buildRow)))))
}

function buildRow(suite) {
  const id = suite.id
  const row = {
    status: el('span', { class: 'cell-status' }),
    counts: el('span', { class: 'cell-counts' }),
    time: el('span', { class: 'cell-time' }),
    when: el('span', { class: 'cell-when' }),
    progress: el('progress', { max: 1, 'aria-label': `${suite.name}: time used, compared with the last run`, hidden: true }),
    action: el('button', { type: 'button', class: 'btn', onclick: once(() => send(isBusy(id) ? 'cancel' : 'run', [id], row.action)) }),
    toggle: el('button', { type: 'button', class: 'toggle', 'aria-expanded': 'false', 'aria-controls': `detail-${id}`,
      onclick: () => { location.hash = openSuite === id ? 'suites' : `suites/${id}` } },
    el('span', { class: 'chevron', 'aria-hidden': 'true' }), el('span', {}, suite.name)),
    detail: el('div', { class: 'detail', id: `detail-${id}`, hidden: true }),
  }
  rows.set(id, row)
  row.item = el('li', { class: 'suite' },
    el('div', { class: 'suite-row' }, el('h3', {}, row.toggle), row.status, row.counts, row.time, row.when, row.action),
    row.progress, row.detail)
  return row.item
}

function countsText(result) {
  const c = countsOf(result)
  if (!c.total) return 'No test results'
  return [`${c.passed} of ${c.total} passed`, c.failed && `${c.failed} failed`, c.skipped && `${c.skipped} skipped`].filter(Boolean).join(', ')
}

function renderSuites() {
  if (rows.size !== suites.length || suites.some((s) => !rows.has(s.id))) buildSuites()
  renderTotals()
  for (const suite of suites) {
    const row = rows.get(suite.id)
    const state = stateOf(suite.id)
    const status = state !== 'idle' ? state : suite.result?.status ?? 'not_run'
    if (row.shown !== status) {
      row.shown = status
      row.status.replaceChildren(badge(status))
      setText(row.action, state === 'idle' ? 'Run' : 'Cancel')
      row.action.setAttribute('aria-label', `${row.action.textContent} ${suite.name}`)
    }
    const started = runState.suites?.[suite.id]?.started_at
    const elapsed = state === 'running' && started ? Math.max(0, (Date.now() - new Date(started)) / 1000) : null
    const before = suite.result?.duration_s
    setText(row.counts, suite.result ? (state === 'idle' ? '' : 'Before: ') + countsText(suite.result) : '')
    setText(row.time, elapsed !== null ? `${Math.floor(elapsed)} s so far` : suite.result ? duration(before) : '')
    setText(row.when, suite.result?.started_at ? ago(suite.result.started_at) : '')
    if (row.parts) setText(row.parts.title, state !== 'idle' && suite.result ? 'Tests of the previous run' : 'Tests')
    row.progress.hidden = elapsed === null || !before
    if (!row.progress.hidden) row.progress.value = Math.min(elapsed / before, 1)
  }
}

/** Show or hide the details (tests and log) of a suite. */
async function setOpenSuite(id) {
  if (openSuite === id) return
  const previous = rows.get(openSuite)
  if (previous) {
    previous.toggle.setAttribute('aria-expanded', 'false')
    previous.detail.hidden = true
    previous.detail.replaceChildren()
    previous.parts = null
  }
  openSuite = rows.has(id) ? id : null
  log.suite = null
  if (!openSuite) return
  const row = rows.get(id)
  row.parts = buildDetail()
  row.detail.replaceChildren(row.parts.root)
  row.detail.hidden = false
  row.toggle.setAttribute('aria-expanded', 'true')
  await loadDetail()
  await readLog()
}

function buildDetail() {
  const parts = {
    search: el('input', { type: 'search', placeholder: 'Test name or file', oninput: () => renderTests() }),
    filter: el('select', { onchange: () => renderTests() },
      [['', 'All'], ['failed', 'Failed'], ['passed', 'Passed'], ['skipped', 'Skipped']].map(([value, word]) => el('option', { value }, word))),
    title: el('h4', {}, 'Tests'),
    shown: el('span', { class: 'shown', role: 'status' }),
    list: el('div', { class: 'tests' }, el('p', { class: 'note' }, 'Loading tests…')),
    log: el('pre', { class: 'log', tabindex: '0', role: 'region', 'aria-label': 'Log' }),
    follow: el('input', { type: 'checkbox', checked: true, onchange: () => { if (parts.follow.checked) parts.log.scrollTop = parts.log.scrollHeight } }),
  }
  // Scrolling up in the log stops following; scrolling back to the end starts it again.
  parts.log.addEventListener('scroll', () => {
    parts.follow.checked = parts.log.scrollHeight - parts.log.scrollTop - parts.log.clientHeight < 24
  })
  parts.root = el('div', { class: 'detail-grid' },
    el('section', {}, parts.title,
      el('div', { class: 'filters' }, el('label', {}, 'Search ', parts.search), el('label', {}, 'Status ', parts.filter), parts.shown),
      parts.list),
    el('section', {}, el('div', { class: 'log-head' }, el('h4', {}, 'Log'), el('label', { class: 'check' }, parts.follow, ' Follow the end')), parts.log))
  return parts
}

async function loadDetail() {
  if (!openSuite) return
  await fullResult(openSuite)
  renderTests()
}

function renderTests() {
  const parts = rows.get(openSuite)?.parts
  if (!parts || !results.has(openSuite)) return
  const result = results.get(openSuite)
  if (!result) {
    setText(parts.shown, '')
    parts.list.replaceChildren(empty('This suite has not been run yet', 'Its tests appear here after the first run.'))
    return
  }
  const order = { failed: 0, skipped: 1, passed: 2 }
  const query = parts.search.value.trim().toLowerCase()
  const all = result.tests ?? []
  const tests = all
    .filter((t) => (!parts.filter.value || t.status === parts.filter.value) && `${t.id} ${t.name} ${t.file} ${(t.tcs ?? []).join(' ')}`.toLowerCase().includes(query))
    .sort((a, b) => (order[a.status] ?? 3) - (order[b.status] ?? 3))
  setText(parts.shown, all.length ? `${tests.length} of ${all.length}` : '')
  parts.list.replaceChildren(
    ...(result.error ? [el('p', { class: 'message error-note' }, result.error)] : []),
    tests.length ? el('ul', { class: 'test-list' }, tests.map(testItem))
      : all.length ? empty('No test matches', 'Change the search or the status filter.')
        : empty('No test results in this run', 'The log may show the reason.'))
}

function testItem(test) {
  return el('li', { class: 'test' },
    el('div', { class: 'test-head' }, badge(test.status), el('span', { class: 'test-name' }, test.name),
      el('span', { class: 'test-time' }, test.duration_ms === null || test.duration_ms === undefined ? '' : test.duration_ms < 1000 ? `${Math.round(test.duration_ms)} ms` : duration(test.duration_ms / 1000))),
    el('p', { class: 'test-file' }, [test.file, ...(test.tcs ?? [])].filter(Boolean).join(' · ')),
    test.message && el('pre', { class: 'message', tabindex: '0', 'aria-label': `Message of ${test.name}` }, test.message),
    test.screenshot && screenshot(test))
}

function screenshot(test) {
  const src = `/api/screenshots/${encodeURIComponent(test.screenshot)}`
  return el('a', { class: 'shot', href: src, target: '_blank', rel: 'noopener' },
    el('img', { src, alt: '', loading: 'lazy' }), el('span', {}, 'Open the screenshot (new tab)'))
}

/** Read the new part of the open suite's log. A new run starts again from the beginning. */
async function readLog() {
  const id = openSuite
  const parts = rows.get(id)?.parts
  if (!parts || log.busy) return
  const run = isBusy(id) ? runState.suites[id].started_at ?? 'queued' : log.run
  const sameRun = log.suite === id && log.run === run
  if (sameRun && !isBusy(id) && log.ended) return
  if (!sameRun) {
    Object.assign(log, { suite: id, run, offset: 0 })
    parts.log.textContent = ''
  }
  log.busy = true
  log.ended = !isBusy(id)     // one more read after the end, to get the last lines
  try {
    const part = stateOf(id) === 'queued' ? { text: '', offset: 0 } : await api(`logs/${encodeURIComponent(id)}?offset=${log.offset}`)
    if (openSuite !== id || log.suite !== id) return
    log.offset = part.offset
    const text = part.text.replace(/\x1b\[[0-9;?]*[A-Za-z]/g, '')   // terminal colour codes
    if (text) {
      if (parts.log.textContent.length > MAX_LOG_CHARS) parts.log.textContent = parts.log.textContent.slice(-MAX_LOG_CHARS / 2)
      parts.log.append(text)
    }
    parts.log.dataset.empty = parts.log.textContent ? '' : isBusy(id) ? 'Waiting for output…' : 'No log yet.'
    if (parts.follow.checked) parts.log.scrollTop = parts.log.scrollHeight
  } finally {
    log.busy = false
  }
}

/* ---------- failures view ---------- */

async function loadFailures() {
  const broken = suites.filter((s) => s.result && (s.result.status !== 'passed' || countsOf(s.result).failed > 0))
  await Promise.all(broken.map((s) => fullResult(s.id)))
  const notRun = suites.filter((s) => !s.result)
  const parts = []
  if (notRun.length) {
    parts.push(el('p', { class: 'callout' }, el('strong', {}, `${plural(notRun.length, 'suite')} not run yet, so failures there are unknown: `), `${notRun.map((s) => s.name).join(', ')}.`))
  }
  for (const suite of broken) {
    const result = results.get(suite.id)
    const failed = (result?.tests ?? []).filter((t) => t.status === 'failed')
    const again = el('button', { type: 'button', class: 'btn', 'data-rerun': suite.id, 'data-focus': `rerun-${suite.id}`, onclick: once(() => send('run', [suite.id], again)) }, 'Run suite again')
    again.setAttribute('aria-label', `Run ${suite.name} again`)
    parts.push(el('section', { class: 'group' },
      el('div', { class: 'group-head' }, el('h2', {}, suite.name), badge(suite.result.status),
        el('a', { href: `#suites/${suite.id}`, 'aria-label': `Tests and log of ${suite.name}` }, 'Tests and log'), again),
      el('div', { class: 'card padded' },
        suite.result.error && el('p', { class: 'message error-note' }, suite.result.error),
        failed.length ? el('ul', { class: 'test-list' }, failed.map(testItem))
          : el('p', { class: 'note' }, 'This run did not finish, so its result is unknown. No failing test was recorded.'))))
  }
  if (!broken.length) {
    parts.push(notRun.length === suites.length ? empty('Nothing has been run yet', 'Run the suites to find failures.')
      : notRun.length ? empty('No failures in the suites that have run', `${suites.length - notRun.length} of ${suites.length} suites have a result.`)
        : empty('No failing tests', `All ${suites.length} suites have run and passed.`))
  }
  replaceKeepingFocus($('failure-list'), parts)
}

/** Replace a list and give focus back to the same button when it still exists. */
function replaceKeepingFocus(box, parts) {
  const key = box.contains(document.activeElement) ? document.activeElement.dataset.focus : null
  box.replaceChildren(...parts)
  if (key) box.querySelector(`[data-focus="${CSS.escape(key)}"]`)?.focus()
}

function renderRerunButtons() {
  for (const button of document.querySelectorAll('[data-rerun]')) {
    const busy = isBusy(button.dataset.rerun)
    button.disabled = busy
    setText(button, busy ? `${STATUS[stateOf(button.dataset.rerun)].word}…` : 'Run suite again')
  }
}

/* ---------- test cases view ---------- */

async function loadTestcases() {
  testcases = (await api('testcases')).items
  const select = $('tc-status')
  const chosen = select.value
  const count = (status) => testcases.filter((tc) => tc.live_status === status).length
  select.replaceChildren(el('option', { value: '' }, `All (${testcases.length})`),
    ...['failed', 'passed', 'skipped', 'not_run', 'manual'].map((s) => el('option', { value: s }, `${STATUS[s].word} (${count(s)})`)))
  select.value = chosen
  renderTestcases()
}

function renderTestcases() {
  const query = $('tc-search').value.trim().toLowerCase()
  const status = $('tc-status').value
  const shown = testcases.filter((tc) => (!status || tc.live_status === status) &&
    [tc.id, tc.requirement, tc.title, tc.expected, ...(tc.automated_by ?? [])].join(' ').toLowerCase().includes(query))
  setText($('tc-shown'), `${shown.length} of ${testcases.length}`)
  if (!shown.length) {
    $('tc-list').replaceChildren(empty(testcases.length ? 'No test case matches' : 'No test cases found', testcases.length ? 'Change the search or the status filter.' : ''))
    return
  }
  const opened = new Set([...document.querySelectorAll('#tc-list details[open]')].map((d) => d.dataset.id))
  $('tc-list').replaceChildren(el('table', { class: 'card table' },
    el('thead', {}, el('tr', {}, ['Case', 'What is checked', 'Live status', 'In the test report'].map((t) => el('th', { scope: 'col' }, t)))),
    el('tbody', {}, shown.map((tc) => el('tr', {},
      el('th', { scope: 'row' }, tc.id, el('span', { class: 'hint' }, tc.requirement)),
      el('td', { class: 'wide' }, el('p', {}, tc.title), tc.expected && el('p', { class: 'hint' }, `Expected: ${tc.expected}`), tcTests(tc, opened.has(tc.id))),
      el('td', {}, badge(tc.live_status)),
      el('td', { 'data-label': 'In the test report: ' }, tc.documented_status || '–'))))))
}

function tcTests(tc, open) {
  const tests = tc.tests ?? []
  if (tests.length) {
    return el('details', { 'data-id': tc.id, open }, el('summary', {}, plural(tests.length, 'automated test')),
      el('ul', { class: 'plain' }, tests.map((t) => el('li', {}, badge(t.status), ' ', el('span', { class: 'code' }, t.id), el('span', { class: 'hint' }, suiteName(t.suite))))))
  }
  const by = tc.automated_by ?? []
  return by.length > 0 && el('details', { 'data-id': tc.id, open }, el('summary', {}, 'Automated, no result yet'),
    el('ul', { class: 'plain' }, by.map((name) => el('li', { class: 'code' }, name))))
}

/* ---------- history view ---------- */

async function loadHistory() {
  const items = (await api('history')).items       // newest first
  if (!items.length) {
    $('history-list').replaceChildren(empty('No runs yet', 'Every finished suite run is listed here.'))
    return
  }
  const known = [...new Set([...suites.map((s) => s.id), ...items.map((r) => r.suite)])]
  const trend = known.map((id) => {
    const runs = items.filter((r) => r.suite === id).slice(0, TREND_RUNS).reverse()
    return el('li', {}, el('span', { class: 'trend-name' }, suiteName(id)),
      runs.length ? el('span', { class: 'trend' }, runs.map((r) => {
        const s = STATUS[r.status] ?? STATUS.error
        const text = `${s.word}, ${fullTime(r.started_at)}, ${countsText(r)}`
        return el('span', { class: `run ${s.tone}`, role: 'img', 'aria-label': text, title: text }, s.icon)
      })) : el('span', { class: 'hint' }, 'No runs yet'))
  })
  $('history-list').replaceChildren(
    el('section', { class: 'group' }, el('h2', {}, 'Trend per suite'),
      el('p', { class: 'note' }, `Up to ${TREND_RUNS} runs, oldest first. ✓ passed, ✕ failed, ! did not finish, ⊘ cancelled.`),
      el('ul', { class: 'card trends' }, trend)),
    el('section', { class: 'group' }, el('h2', {}, 'Recent runs'),
      el('table', { class: 'card table' },
        el('thead', {}, el('tr', {}, ['Suite', 'Result', 'Tests', 'Duration', 'Started'].map((t) => el('th', { scope: 'col' }, t)))),
        el('tbody', {}, items.slice(0, 60).map((r) => el('tr', {},
          el('th', { scope: 'row' }, suiteName(r.suite)),
          el('td', {}, badge(r.status)),
          el('td', { class: 'wide' }, countsText(r), r.error && el('p', { class: 'hint' }, r.error),
            r.failed_tests?.length > 0 && el('details', {}, el('summary', {}, plural(r.failed_tests.length, 'failed test')),
              el('ul', { class: 'plain' }, r.failed_tests.map((t) => el('li', { class: 'code' }, t))))),
          el('td', { class: 'nowrap', 'data-label': 'Took ' }, duration(r.duration_s)),
          el('td', { class: 'nowrap' }, fullTime(r.started_at))))))))
}

/* ---------- open items view ---------- */

async function loadOpenItems() {
  const items = (await api('open-items')).items
  const areas = [...new Set(items.map((i) => i.area))]
  $('open-item-list').replaceChildren(...(items.length ? areas.map((area) =>
    el('section', { class: 'group' }, el('h2', {}, area),
      el('ul', { class: 'card lines' }, items.filter((i) => i.area === area).map((i) => el('li', {}, el('p', {}, i.item), el('p', { class: 'hint' }, i.source))))))
    : [empty('No open items', '')]))
}

/* ---------- views, theme, start ---------- */

/** Read the data of the current view from the server. */
async function loadView() {
  const load = { suites: loadDetail, failures: loadFailures, testcases: loadTestcases, history: loadHistory, 'open-items': loadOpenItems }[view]
  await load()
}

function render() {
  renderHeader()
  renderSuites()
  renderRerunButtons()
}

/** The URL hash is the view, plus the open suite: #failures, #suites/e2e-student. */
async function followHash() {
  const [name, suite] = location.hash.slice(1).split('/')
  if (name === 'content') return                       // the skip link
  view = VIEWS.includes(name) ? name : 'suites'
  for (const v of VIEWS) {
    const selected = v === view
    $(`view-${v}`).hidden = !selected
    $(`tab-${v}`).setAttribute('aria-selected', String(selected))
    $(`tab-${v}`).tabIndex = selected ? 0 : -1
  }
  $(`tab-${view}`).scrollIntoView({ block: 'nearest', inline: 'nearest' })
  if (!loaded) return
  try {
    if (view === 'suites') {
      const cameFromAnotherView = suite && suite !== openSuite
      await setOpenSuite(suite)
      if (cameFromAnotherView) rows.get(suite)?.item.scrollIntoView({ block: 'nearest' })
    }
    await loadView()
    render()
  } catch (error) {
    showOffline(error)
  }
}

function setTheme(theme) {
  if (theme) document.documentElement.dataset.theme = theme
  const dark = theme ? theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches
  setText($('theme'), dark ? 'Light mode' : 'Dark mode')
}

function readTheme() {
  try { return localStorage.getItem('qa.theme') } catch { return null }
}

setTheme(readTheme())
matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => setTheme(readTheme()))
$('theme').addEventListener('click', () => {
  const next = $('theme').textContent === 'Light mode' ? 'light' : 'dark'
  try { localStorage.setItem('qa.theme', next) } catch { /* private window: the choice lasts until reload */ }
  setTheme(next)
})

for (const v of VIEWS) $(`tab-${v}`).addEventListener('click', () => { location.hash = v })
document.querySelector('[role=tablist]').addEventListener('keydown', (event) => {
  const now = VIEWS.indexOf(view)
  const next = { ArrowRight: now + 1, ArrowLeft: now - 1, Home: 0, End: VIEWS.length - 1 }[event.key]
  if (next === undefined) return
  event.preventDefault()
  const target = VIEWS[(next + VIEWS.length) % VIEWS.length]
  location.hash = target
  $(`tab-${target}`).focus()
})
$('run-all').addEventListener('click', once(() => send('run', [], $('run-all'))))
$('cancel-all').addEventListener('click', once(() => send('cancel', [], $('cancel-all'))))
$('retry').addEventListener('click', poll)
$('problem-close').addEventListener('click', () => showProblem(null))
$('tc-search').addEventListener('input', renderTestcases)
$('tc-status').addEventListener('change', renderTestcases)
addEventListener('hashchange', followHash)

await followHash()
await poll()
await followHash()      // now that the suites are known, open the one named in the URL
