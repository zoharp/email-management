import React, { useEffect, useRef, useState } from 'react'
import { api, post } from './lib.js'
import { loadStars } from './Star.jsx'
import { BackBar, go, useTrail } from './nav.jsx'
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
  ['Relationships', [['orgs', 'Customers'], ['people', 'People'], ['peoplestats', 'People dashboard']]],
  ['Learning', [['topics', 'Topics'], ['playbook', 'Playbook'], ['activity', 'Activity'], ['usage', 'Claude usage'], ['settings', 'Settings'], ['help', 'Help']]],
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

function NavList({ active, status, onPick }) {
  return <>
    {NAV.map(([sec, items]) => <div key={sec}>
      <div className="navsec">{sec}</div>
      {items.map(([k, label]) => <button key={k} className={'nav' + (active === k ? ' on' : '')} onClick={() => { go('/' + k); onPick && onPick() }}>
        <span>{label}</span>{k === 'review' && status?.reviewCount != null && <span className="navcount">{status.reviewCount}</span>}
      </button>)}
    </div>)}
    {status && <UsageTile onPick={onPick} />}
    {status && <div className="acct">
      <div className="acctmail">{status.email}</div>
      {lights(status).map(([name, color, tip, state, detail]) => <div key={name} className="acctlight" title={tip}>
        <span className={'dot ' + color} aria-hidden="true" />
        <div><div><b>{name}</b> <span className={'acctstate ' + color}>{state}</span></div>
          {detail && <div className="acctdetail">{detail}</div>}</div>
      </div>)}
      <div className="acctfacts">
        <div>{Number(status.kept_threads || 0).toLocaleString()} conversations</div>
        {status.timezone && <div>{status.timezone}</div>}
        <div>{status.gmail_can_send ? 'Sends only what you approve' : 'Sending is off'}</div>
      </div>
      <button className="lnk verlink" onClick={() => { go('/releases'); onPick && onPick() }}>v{status.version} · Release notes{isNewVersion(status.version) && <span className="newtag">New</span>}</button>
    </div>}
  </>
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
  const poll = () => api('/sync').then((x) => {
    setSt(x)
    if (x.last_sync_at !== seen.current || (was.current && !x.running)) { seen.current = x.last_sync_at; loadStars() }
    if (was.current && !x.running) {
      const changed = x.last_result && (x.last_result.new || x.last_result.updated || x.last_result.threads)
      if (x.trigger === 'auto') { if (changed) setPending(true) } else onFinished()
    }
    was.current = x.running
  }).catch(() => {})
  useEffect(() => { poll(); const t = setInterval(poll, st?.running ? 2000 : 30000); return () => clearInterval(t) }, [st?.running])
  useEffect(() => { const f = () => { was.current = true; poll() }; window.addEventListener('om-sync', f); return () => window.removeEventListener('om-sync', f) }, [])
  if (!st) return null
  if (st.gmail_connected === false) return <a className="syncbar warn" href="/api/auth/google?gmail=1" title="Lets the app read your Gmail (read-only) so it can update by itself">Connect Gmail</a>
  const scan = () => { setErr(''); post('/sync', {}).then((x) => { setSt(x); was.current = true }).catch((x) => setErr(x.message)) }
  if (st.running) {
    const n = st.total ? `${st.read} of ${st.total}` : st.read ? `${st.read} read` : ''
    return <div className="syncbar" role="status" aria-live="polite" title={st.note || st.phase}>
      <span className="spin" aria-hidden="true" /><span className="syncwide">{st.phase || 'Scanning'}{n && ` · ${n}`}{st.note && ' · Google asked to slow down'}</span>
      <span className="syncnarrow">{n || 'Scanning'}</span>
    </div>
  }
  if (pending) return <div className="syncbar"><span className="syncwide">New mail arrived</span>
    <button className="btn2 small" onClick={() => { setPending(false); onFinished() }}>Show</button></div>
  const r = st.last_result
  const said = st.error || err || (r ? (r.kind === 'update' ? (r.new ? `${r.new} new · ${r.updated} updated` : r.changed ? `${r.changed} updated` : 'No changes') : r.kind === 'earlier' ? `${r.threads} earlier conversations read` : `${r.threads} read`) : '')
  return <div className={'syncbar' + (st.error || err ? ' warn' : '')} title={said}>
    <span className="syncwide">Updated {ago(st.last_sync_at)}{said && ` · ${said}`}</span>
    <button className="btn2 small" onClick={scan} aria-label="Scan Gmail now">
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M20 12a8 8 0 1 1-2.3-5.6M20 4v5h-5" /></svg>
      <span>Scan now</span></button>
  </div>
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
  if (needLogin) return <Login onDone={load} err={loginErr} />
  const active = SCREEN_OF[r.screen] || r.screen
  const P = { status, param: r.param, q: r.q, reload: load }
  const screens = {
    home: <Home {...P} />, review: <Review {...P} />, thread: <Thread {...P} />, insights: <Insights {...P} />, orgs: <Orgs {...P} />, org: <Org {...P} />,
    people: <People {...P} />, person: <Person {...P} />, peoplestats: <PeopleStats {...P} />, tasks: <Tasks {...P} />, search: <Search {...P} />, topics: <Topics {...P} />, topic: <Topic {...P} />, knowledge: <Knowledge {...P} />,
    playbook: <Playbook {...P} />, activity: <Activity {...P} />, usage: <Usage {...P} />, assistant: <Assistant {...P} />, settings: <Settings {...P} />, help: <Help {...P} />, releases: <ReleaseNotesScreen {...P} />,
  }
  return <div className="app">
    <nav className="side" aria-label="Main"><div className="brand" style={{ padding: '4px 8px 10px' }}><Logo /> Orcanos Mail</div><NavList active={active} status={status} /></nav>
    <div className="main">
      <div className="topwrap">
      <div className="topbar">
        <button className="iconbtn menubtn" aria-label="Menu" onClick={() => setDrawer(true)}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16" /></svg></button>
        <div className="brand"><Logo /></div>
        <form className="searchbox" role="search" onSubmit={(e) => { e.preventDefault(); if (q.trim()) go('/search?q=' + encodeURIComponent(q.trim())) }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#6B6580" strokeWidth="2" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>
          <label className="sr" htmlFor="gq">Search mail</label>
          <input id="gq" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search all mail — words, from:, account:" enterKeyHint="search" />
        </form>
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
    {drawer && <div className="drawer" onClick={() => setDrawer(false)}>
      <nav aria-label="Menu" onClick={(e) => e.stopPropagation()}><div className="brand" style={{ padding: '4px 8px' }}><Logo /> Orcanos Mail</div>
        <NavList active={active} status={status} onPick={() => setDrawer(false)} /></nav>
    </div>}
  </div>
}

// Short on-screen help. Dismissed hints stay hidden (per device); Help screen lists everything.
// Priority badge; P1 gets the flag so high priority stands out in every list
export function Prio({ p }) {
  return p === 'P1' ? <span className="P1 hi" title="High priority">⚑ P1</span> : <span className={p}>{p}</span>
}

export function Hint({ id, children }) {
  const k = 'om-hint-' + id
  const [hidden, setHidden] = useState(() => localStorage.getItem(k) === '1')
  if (hidden) return null
  return <div className="hint" role="note">
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#5C35A8" strokeWidth="2" aria-hidden="true" style={{ flexShrink: 0, marginTop: 1 }}><circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 8h.01" /></svg>
    <span>{children}</span>
    <button aria-label="Hide this hint" onClick={() => { localStorage.setItem(k, '1'); setHidden(true) }}>✕</button>
  </div>
}

export function Loading({ err }) {
  return err ? <div className="err">{String(err.message || err)}</div> : <div className="empty">Loading…</div>
}
