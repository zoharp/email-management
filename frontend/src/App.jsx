import React, { useEffect, useRef, useState } from 'react'
import SearchBox from './SearchBox.jsx'
import { api, post, syncBody } from './lib.js'
import { loadStars } from './Star.jsx'
import { loadTopicTags } from './TopicTag.jsx'
import { loadCustomerTags } from './CustomerTag.jsx'
import { loadRoleTags } from './RoleTag.jsx'
import { BackBar, go, useTrail } from './nav.jsx'
import { attachPearl } from './pearl.js'
import './pearl.css'
import { ActionProblem } from './ActionJobs.jsx'
import { TopicJobs } from './TopicJobs.jsx'
import Home from './screens/Home.jsx'
import Review from './screens/Review.jsx'
import Thread from './screens/Thread.jsx'
import Insights from './screens/Insights.jsx'
import { Orgs, Org, People } from './screens/Crm.jsx'
import { PeopleStats, Person } from './screens/People.jsx'
import Tasks from './screens/Tasks.jsx'
import Search from './screens/Search.jsx'
import { Topics, Topic } from './screens/Topics.jsx'
import Playbook from './screens/Playbook.jsx'
import Knowledge from './screens/Knowledge.jsx'
import Sources from './screens/Sources.jsx'
import { Settings, Activity, ReleaseNotesScreen, isNewVersion } from './screens/Settings.jsx'
import Help from './screens/Help.jsx'
import Usage, { UsageTile } from './screens/Usage.jsx'
import Assistant from './screens/Assistant.jsx'

// Hash routes keep the phone's back button working: #/review, #/thread/<id>, #/org/<id>, #/topic/<key>, #/search?q=
function useRoute() {
  const { entry } = useTrail()
  const [path, qs] = entry.path.split('?')
  const [, screen, param] = path.split('/')
  return { id: entry.id, screen: screen || 'home', param: param ? decodeURIComponent(param) : null, q: new URLSearchParams(qs || '') }
}
export { go }

const NAV = [
  ['Daily', [['home', 'Home'], ['review', 'Review'], ['insights', 'Insights'], ['tasks', 'Tasks'], ['assistant', 'My assistant'], ['search', 'Search']]],
  ['Relationships', [['orgs', 'Customers'], ['prospects', 'Prospects'], ['people', 'People'], ['peoplestats', 'People dashboard']]],
  ['Learning', [['topics', 'Topics'], ['sources', 'Data sources'], ['playbook', 'Playbook'], ['activity', 'Activity'], ['usage', 'Claude usage'], ['settings', 'Settings'], ['help', 'Help']]],
]
const BOTTOM = [['home', 'Home', 'M4 11l8-7 8 7v9h-5v-6H9v6H4z'], ['review', 'Review', 'M4 6h16M4 12h16M4 18h10'], ['insights', 'Insights', 'M12 3v18M5 10v11M19 14v7'],
  ['tasks', 'Tasks', 'M5 12l4 4L19 6'], ['orgs', 'Customers', 'M4 20V8l8-4 8 4v12M9 20v-6h6v6'], ['more', 'More', 'M5 12h.01M12 12h.01M19 12h.01']]
const SCREEN_OF = { thread: 'review', org: 'orgs', topic: 'topics', person: 'people', knowledge: 'playbook', releases: 'settings' }

function Logo() {
  return <svg width="24" height="24" viewBox="0 0 26 26" aria-hidden="true"><circle cx="13" cy="13" r="10" fill="none" stroke="#5C35A8" strokeWidth="3" /><circle cx="13" cy="13" r="4" fill="#F5A623" /></svg>
}

// Green / amber / red lights: is Gmail connected, is Claude (AI) on. Click → Settings.
function lights(s) {
  const can = ['Read', s.gmail_can_draft && 'Drafts', s.gmail_can_send && 'Send', s.gmail_can_write && s.live_writes_allowed && 'Changes'].filter(Boolean).join(' · ')
  const gmail = s.mode === 'fake' ? ['amber', 'Gmail: demo mailbox (synthetic data)', 'Demo', 'Synthetic data']
    : !s.gmail_connected ? ['red', 'Gmail: not connected', 'Not connected', '']
    : ['green', 'Gmail: connected · ' + can.toLowerCase() + (s.gmail_can_send ? ' (each email approved by you)' : ' · sending off'), 'Connected', can]
  const claude = s.claude_ready ? ['green', 'Claude: on (API key set) — AI summaries, briefs and drafts', 'On', 'AI summaries and drafts']
    : ['red', 'Claude: off (no ANTHROPIC_API_KEY) — plain summaries and templates only', 'Off', 'No API key']
  return [['Gmail', ...gmail], ['Claude', ...claude]]
}
function StatusLights({ status }) {
  return <button className="lights" onClick={() => go('/settings')} aria-label={lights(status).map((l) => l[2]).join('. ')}>
    {lights(status).map(([name, color, tip]) => <span key={name} className="light" title={tip}>
      <span className={'dot ' + color} aria-hidden="true" /><span className="lightname">{name}</span></span>)}
  </button>
}

// Menu sections fold (click the section name); folded ones are remembered on this device.
// The open screen's section always shows, so the current page is never hidden.
const FOLD_KEY = 'om-nav-folded'
function useFolded() {
  const [f, setF] = useState(() => { try { return JSON.parse(localStorage.getItem(FOLD_KEY)) || {} } catch { return {} } })
  const toggle = (sec) => setF((o) => { const n = { ...o, [sec]: !o[sec] }; try { localStorage.setItem(FOLD_KEY, JSON.stringify(n)) } catch { /* private mode */ } return n })
  return [f, toggle]
}

function NavList({ active, status, onPick }) {
  const [folded, toggle] = useFolded()
  return <>
    <div className="navlist">
    {NAV.map(([sec, items]) => {
      const shut = !!folded[sec]
      return <div key={sec} className="navgroup">
        <button type="button" className="navsec" aria-expanded={!shut} title={shut ? 'Show this section' : 'Fold this section'} onClick={() => toggle(sec)}>
          <span>{sec}</span><span className={'navfold' + (shut ? ' shut' : '')} aria-hidden="true">▾</span></button>
        {items.filter(([k]) => !shut || k === active).map(([k, label]) => <button key={k} className={'nav' + (active === k ? ' on' : '')} onClick={() => { go('/' + k); onPick && onPick() }}>
          <span>{label}</span>{k === 'review' && status?.reviewCount != null && <span className="navcount">{status.reviewCount}</span>}
        </button>)}
      </div>
    })}
    </div>
    {status && <div className="navfoot">
    <UsageTile onPick={onPick} />
    <div className="acct">
      <div className="acctfacts">
        <div>{Number(status.kept_threads || 0).toLocaleString()} conversations</div>
        {status.timezone && <div>{status.timezone}</div>}
        <div>{status.gmail_can_send ? 'Sends only what you approve' : 'Sending is off'}</div>
      </div>
      <button className="lnk verlink" onClick={() => { go('/releases'); onPick && onPick() }}>v{status.version} · Release notes{isNewVersion(status.version) && <span className="newtag">New</span>}</button>
    </div>
    </div>}
  </>
}

// Logo, app name and the signed-in mailbox, top left of the side menu and the phone drawer
function Brand({ status }) {
  return <div className="sidebrand"><div className="brand"><Logo /> Orcanos Mail</div>
    {status?.email && <div className="brandmail" title="Signed-in mailbox">{status.email}</div>}</div>
}

function Login({ onDone, err: err0 }) {
  const [key, setKey] = useState(''); const [err, setErr] = useState(err0 || ''); const [h, setH] = useState(null)
  useEffect(() => { api('/health').then(setH).catch(() => setH({})) }, [])
  return <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16 }}>
    <div className="card stack" style={{ maxWidth: 380, width: '100%', padding: 24 }}>
      <div className="brand"><Logo /> Orcanos Mail</div>
      <h1 className="h1">Sign in</h1>
      {h?.google_sign_in && <a className="btn" href="/api/auth/google" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', textDecoration: 'none' }}>Sign in with Google</a>}
      {h?.key_sign_in && <form className="stack" onSubmit={async (e) => {
        e.preventDefault(); try { await post('/login', { key }); onDone() } catch (x) { setErr(x.message) } }}>
        <label className="lbl" htmlFor="k">Access key</label>
        <input id="k" className="inp" type="password" autoComplete="current-password" value={key} onChange={(e) => setKey(e.target.value)} />
        <button className={h?.google_sign_in ? 'btn2' : 'btn'}>Sign in with key</button>
      </form>}
      {err && <div className="err">{err}</div>}
      <div className="meta">Only the mailbox owner can sign in. Sign-in reads your Google name and email, nothing from Gmail.</div>
    </div>
  </div>
}

function ago(iso) {
  if (!iso) return 'never'
  const m = Math.round((Date.now() - Date.parse(iso)) / 60000)
  if (m < 1) return 'just now'
  if (m < 60) return `${m} min ago`
  const h = Math.round(m / 60)
  return h < 24 ? `${h} h ago` : `${Math.round(h / 24)} d ago`
}

// Last update + Scan now. Polls while a scan runs. After Scan now the screens reload at once; after an automatic
// update they wait for "Show" so ticked rows aren't lost mid-review.
function SyncBar({ onFinished }) {
  const [st, setSt] = useState(null); const [err, setErr] = useState(''); const [pending, setPending] = useState(false)
  const was = useRef(false); const seen = useRef()
  // panel at the top right for scans the user started (Scan now, Scan earlier mail): progress, then the result
  const [panel, setPanel] = useState(null)   // null | 'run' | 'done'
  const hideT = useRef()
  const poll = () => api('/sync').then((x) => {
    setSt(x)
    if (x.running && ['button', 'earlier'].includes(x.trigger)) { clearTimeout(hideT.current); setPanel('run') }
    else if (!x.running) setPanel((p) => {
      if (p !== 'run') return p
      clearTimeout(hideT.current); hideT.current = setTimeout(() => setPanel(null), 10000); return 'done'
    })
    // An automatic update can start and end between two polls (30 s apart): a newer last_sync_at counts as one finished
    const missed = seen.current !== undefined && x.last_sync_at !== seen.current && !x.running && !was.current
    if (x.last_sync_at !== seen.current || (was.current && !x.running)) { seen.current = x.last_sync_at; loadStars(); loadTopicTags(); loadCustomerTags(); loadRoleTags() }
    if ((was.current || missed) && !x.running) {
      const changed = x.last_result && (x.last_result.new || x.last_result.updated || x.last_result.threads)
      window.dispatchEvent(new Event('om-synced'))      // Review drops what was moved to Trash / Handled meanwhile (R148)
      if (x.trigger === 'auto') { if (changed) setPending(true) }
      else if (x.trigger === 'review') { if (x.last_result?.new) setPending(true) }   // opened Review: only new mail asks for Show
      else onFinished()
    }
    was.current = x.running
  }).catch(() => {})
  useEffect(() => { poll(); const t = setInterval(poll, st?.running ? 2000 : 30000); return () => clearInterval(t) }, [st?.running])
  useEffect(() => { const f = () => { was.current = true; poll() }; window.addEventListener('om-sync', f); return () => window.removeEventListener('om-sync', f) }, [])
  if (!st) return null
  if (st.gmail_connected === false) return <a className="syncbar warn" href="/api/auth/google?gmail=1" title="Lets the app read your Gmail (read-only) so it can update by itself">Connect Gmail</a>
  const scan = () => {
    setErr(''); clearTimeout(hideT.current); setPanel('run')
    post('/sync', syncBody()).then((x) => { setSt(x); was.current = true }).catch((x) => { setErr(x.message); setPanel('done') })
  }
  const r = st.last_result
  const said = st.error || err || (r ? (r.kind === 'update' ? (r.new ? `${r.new} new · ${r.updated} updated` : r.changed ? `${r.changed} updated` : 'No changes') : r.kind === 'earlier' ? `${r.threads} earlier conversations read` : `${r.threads} read`) : '')
  const close = () => { clearTimeout(hideT.current); setPanel(null) }
  const pct = st.running && st.total ? Math.min(100, Math.round((st.read / st.total) * 100)) : null
  const box = panel && <div className={'scanpanel' + (panel === 'done' && (st.error || err) ? ' warn' : panel === 'done' ? ' ok' : '')} role="status" aria-live="polite">
    {panel === 'run' ? <>
      <div className="scanrow"><span className="spin" aria-hidden="true" /><b>{st.running ? (st.phase || 'Scanning') : 'Starting the scan…'}</b></div>
      <div className="meta">{st.total ? `${st.read} of ${st.total} conversations` : st.read ? `${st.read} conversations read` : 'Checking Gmail for changes'}
        {st.new > 0 && ` · ${st.new} new`}{st.failed > 0 && ` · ${st.failed} failed`}</div>
      <div className={'scanprog' + (pct === null ? ' any' : '')}><i style={pct === null ? undefined : { width: pct + '%' }} /></div>
      {st.note && <div className="meta">Google asked to slow down: waiting a moment.</div>}
    </> : <>
      <div className="scanrow"><b>{st.error || err ? 'Scan stopped' : 'Scan done'}</b>
        <button className="toastx" aria-label="Dismiss message" onClick={close}>✕</button></div>
      <div className="meta">{said || 'No changes'}</div>
    </>}
  </div>
  if (st.running) {
    const n = st.total ? `${st.read} of ${st.total}` : st.read ? `${st.read} read` : ''
    return <><div className="syncbar" role="status" aria-live="polite" title={st.note || st.phase}>
      <span className="spin" aria-hidden="true" /><span className="syncwide">{st.phase || 'Scanning'}{n && ` · ${n}`}{st.note && ' · Google asked to slow down'}</span>
      <span className="syncnarrow">{n || 'Scanning'}</span>
    </div>{box}</>
  }
  if (pending) return <><div className="syncbar"><span className="syncwide">New mail arrived</span>
    <button className="btn2 small" onClick={() => { setPending(false); onFinished() }}>Show</button></div>{box}</>
  return <>{box}<div className={'syncbar' + (st.error || err ? ' warn' : '')} title={said}>
    <span className="syncwide">Updated {ago(st.last_sync_at)}{said && ` · ${said}`}</span>
    <button className="btn2 small" onClick={scan} aria-label="Scan Gmail now">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M20 12a8 8 0 1 1-2.3-5.6M20 4v5h-5" /></svg>
      <span>Scan now</span></button>
  </div></>
}

// Google sends the browser back to /?code=...&state=... — finish the sign-in, then clean the address bar.
const RETURN = new URLSearchParams(window.location.search)
const finishing = RETURN.get('code') && RETURN.get('state')
  ? post('/auth/google/finish', { code: RETURN.get('code'), state: RETURN.get('state') })
    .then(() => '', (x) => x.message).finally(() => window.history.replaceState(window.history.state, '', window.location.pathname + window.location.hash))
  : Promise.resolve('')

export default function App() {
  const r = useRoute()
  const [status, setStatus] = useState(null)
  const [needLogin, setNeedLogin] = useState(false)
  const [loginErr, setLoginErr] = useState('')
  const [fresh, setFresh] = useState(0)
  const [drawer, setDrawer] = useState(false)
  const [q, setQ] = useState('')
  const load = () => api('/status').then((s) => { setStatus(s); setNeedLogin(false) }).catch(() => {})
  useEffect(() => { finishing.then((e) => { setLoginErr(e); load() }); const f = () => setNeedLogin(true); window.addEventListener('om-auth', f); return () => window.removeEventListener('om-auth', f) }, [])
  // a company page tells the side menu its type: a prospect marks Prospects, not Customers
  const [orgKind, setOrgKind] = useState(null)
  useEffect(() => { const f = (e) => setOrgKind(e.detail); window.addEventListener('om-org-kind', f); return () => window.removeEventListener('om-org-kind', f) }, [])
  // the page's own scrollbar, on every screen (R122)
  useEffect(() => (needLogin ? undefined : attachPearl({ root: document.querySelector('.main'), top: () => document.querySelector('.topwrap')?.getBoundingClientRect().bottom || 0 })), [needLogin])
  if (needLogin) return <Login onDone={load} err={loginErr} />
  const active = r.screen === 'org' && orgKind === 'prospect' ? 'prospects' : SCREEN_OF[r.screen] || r.screen
  const P = { status, param: r.param, q: r.q, reload: load }
  const screens = {
    home: <Home {...P} />, review: <Review {...P} />, thread: <Thread {...P} />, insights: <Insights {...P} />, orgs: <Orgs key="orgs" {...P} />, prospects: <Orgs key="prospects" {...P} start="prospect" />, org: <Org {...P} />,
    people: <People {...P} />, person: <Person {...P} />, peoplestats: <PeopleStats {...P} />, tasks: <Tasks {...P} />, search: <Search {...P} />, topics: <Topics {...P} />, topic: <Topic {...P} />, knowledge: <Knowledge {...P} />, sources: <Sources key="sources" {...P} />,
    playbook: <Playbook {...P} />, activity: <Activity {...P} />, usage: <Usage {...P} />, assistant: <Assistant {...P} />, settings: <Settings {...P} />, help: <Help {...P} />, releases: <ReleaseNotesScreen {...P} />,
  }
  return <div className="app">
    <nav className="side" aria-label="Main"><Brand status={status} /><NavList active={active} status={status} /></nav>
    <div className="main">
      <div className="topwrap">
      <div className="topbar">
        <button className="iconbtn menubtn" aria-label="Menu" onClick={() => setDrawer(true)}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16" /></svg></button>
        <div className="brand"><Logo /></div>
        <SearchBox q={q} setQ={setQ} onSubmit={() => { if (q.trim()) go('/search?q=' + encodeURIComponent(q.trim())) }} />
        {status && <StatusLights status={status} />}
        {status && <SyncBar onFinished={() => { load(); setFresh((n) => n + 1) }} />}
      </div>
      <BackBar />
      </div>
      {status?.mode === 'fake' && <div className="meta" style={{ textAlign: 'center', padding: '4px 8px', background: '#FFF6E5' }}>Demo data — your real mailbox is not connected.</div>}
      <main className="content" key={r.id + fresh}>{/* a new screen for every step, so nothing typed on one carries over to another */}
        {screens[r.screen] || screens.home}</main>
    </div>
    <nav className="bottomnav" aria-label="Quick">
      {BOTTOM.map(([k, label, d]) => <button key={k} className={active === k ? 'on' : ''} onClick={() => (k === 'more' ? setDrawer(true) : go('/' + k))}>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true"><path d={d} /></svg>{label}</button>)}
    </nav>
    <TopicJobs />
    <ActionProblem />
    {drawer && <div className="drawer" onClick={() => setDrawer(false)}>
      <nav aria-label="Menu" onClick={(e) => e.stopPropagation()}><Brand status={status} />
        <NavList active={active} status={status} onPick={() => setDrawer(false)} /></nav>
    </div>}
  </div>
}

// Short on-screen help. Dismissed hints stay hidden (per device); Help screen lists everything.
// Priority badge; P1 gets the flag so high priority stands out in every list
// `knot` = a name: a P1 also becomes a red knot on the page's pearl scrollbar (pearl.js)
export function Prio({ p, knot }) {
  return p === 'P1' ? <span className="P1 hi" data-pearl={knot || undefined} title="High priority">⚑ P1</span> : <span className={p}>{p}</span>
}

// Short on-screen help: a small ⓘ that is always there; mouse over (tap on a phone) opens a white card.
// Put it inside the page title (<h1>… <Hint/></h1>) or next to the section it explains. `id` names it for tests.
export function Hint({ id, children }) {
  const [open, setOpen] = useState(false)
  const [pinned, setPinned] = useState(false)
  const ref = useRef(null)
  useEffect(() => {
    if (!pinned) return
    const off = (e) => { if (!ref.current?.contains(e.target)) { setPinned(false); setOpen(false) } }
    const esc = (e) => { if (e.key === 'Escape') { setPinned(false); setOpen(false) } }
    document.addEventListener('pointerdown', off); document.addEventListener('keydown', esc)
    return () => { document.removeEventListener('pointerdown', off); document.removeEventListener('keydown', esc) }
  }, [pinned])
  return <span className="hint" data-hint={id} ref={ref}
    onMouseEnter={() => setOpen(true)} onMouseLeave={() => { if (!pinned) setOpen(false) }}>
    <button type="button" className="hint-i" aria-label="What is this?" aria-expanded={open}
      onClick={() => { const p = !pinned; setPinned(p); setOpen(p) }} onFocus={() => setOpen(true)} onBlur={() => { if (!pinned) setOpen(false) }}>
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 8h.01" /></svg>
    </button>
    {open && <span className="hint-card" role="tooltip">{children}</span>}
  </span>
}

export function Loading({ err }) {
  return err ? <div className="err">{String(err.message || err)}</div> : <div className="empty">Loading…</div>
}
