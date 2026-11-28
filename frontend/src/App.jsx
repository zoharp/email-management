import React, { useEffect, useState } from 'react'
import { api, post } from './lib.js'
import Review from './screens/Review.jsx'
import Thread from './screens/Thread.jsx'
import Insights from './screens/Insights.jsx'
import { Orgs, Org, People } from './screens/Crm.jsx'
import Tasks from './screens/Tasks.jsx'
import Search from './screens/Search.jsx'
import { Topics, Topic } from './screens/Topics.jsx'
import Playbook from './screens/Playbook.jsx'
import { Settings, Activity, Help } from './screens/Settings.jsx'

// Hash routes keep the phone's back button working: #/review, #/thread/<id>, #/org/<id>, #/topic/<key>, #/search?q=
function useRoute() {
  const parse = () => {
    const [path, qs] = (window.location.hash.slice(1) || '/review').split('?')
    const [, screen, param] = path.split('/')
    return { screen: screen || 'review', param: param ? decodeURIComponent(param) : null, q: new URLSearchParams(qs || '') }
  }
  const [r, setR] = useState(parse)
  useEffect(() => { const f = () => { setR(parse()); window.scrollTo(0, 0) }; window.addEventListener('hashchange', f); return () => window.removeEventListener('hashchange', f) }, [])
  return r
}
export const go = (path) => { window.location.hash = path }

const NAV = [
  ['Daily', [['review', 'Review'], ['insights', 'Insights'], ['tasks', 'Tasks'], ['search', 'Search']]],
  ['Relationships', [['orgs', 'Customers'], ['people', 'People']]],
  ['Learning', [['topics', 'Learned topics'], ['playbook', 'Playbook'], ['activity', 'Activity'], ['settings', 'Settings'], ['help', 'Help']]],
]
const BOTTOM = [['review', 'Review', 'M4 6h16M4 12h16M4 18h10'], ['insights', 'Insights', 'M12 3v18M5 10v11M19 14v7'],
  ['tasks', 'Tasks', 'M5 12l4 4L19 6'], ['orgs', 'Customers', 'M4 20V8l8-4 8 4v12M9 20v-6h6v6'], ['more', 'More', 'M5 12h.01M12 12h.01M19 12h.01']]
const SCREEN_OF = { thread: 'review', org: 'orgs', topic: 'topics' }

function Logo() {
  return <svg width="24" height="24" viewBox="0 0 26 26" aria-hidden="true"><circle cx="13" cy="13" r="10" fill="none" stroke="#5C35A8" strokeWidth="3" /><circle cx="13" cy="13" r="4" fill="#F5A623" /></svg>
}

function NavList({ active, status, onPick }) {
  return <>
    {NAV.map(([sec, items]) => <div key={sec}>
      <div className="navsec">{sec}</div>
      {items.map(([k, label]) => <button key={k} className={'nav' + (active === k ? ' on' : '')} onClick={() => { go('/' + k); onPick && onPick() }}>
        <span>{label}</span>{k === 'review' && status?.reviewCount != null && <span className="navcount">{status.reviewCount}</span>}
      </button>)}
    </div>)}
    {status && <div className="acct">
      <div style={{ fontWeight: 600, color: '#1A1631', wordBreak: 'break-all' }}>{status.email}</div>
      <div>{status.mode === 'fake' ? 'Demo mailbox (synthetic data)' : status.gmail_connected ? 'Gmail connected (read-only)' : 'Gmail not connected'}</div>
      <div>{status.kept_threads} conversations · {status.timezone}</div>
      <div>Never sends email</div>
    </div>}
  </>
}

function Login({ onDone }) {
  const [key, setKey] = useState(''); const [err, setErr] = useState('')
  return <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16 }}>
    <form className="card stack" style={{ maxWidth: 380, width: '100%', padding: 24 }} onSubmit={async (e) => {
      e.preventDefault(); try { await post('/login', { key }); onDone() } catch (x) { setErr(x.message) } }}>
      <div className="brand"><Logo /> Orcanos Mail</div>
      <h1 className="h1">Sign in</h1>
      <label className="lbl" htmlFor="k">Access key</label>
      <input id="k" className="inp" type="password" autoComplete="current-password" value={key} onChange={(e) => setKey(e.target.value)} />
      {err && <div className="err">{err}</div>}
      <button className="btn">Sign in</button>
      <div className="meta">Google sign-in replaces this key when the app moves to Fly.io.</div>
    </form>
  </div>
}

export default function App() {
  const r = useRoute()
  const [status, setStatus] = useState(null)
  const [needLogin, setNeedLogin] = useState(false)
  const [drawer, setDrawer] = useState(false)
  const [q, setQ] = useState('')
  const load = () => api('/status').then((s) => { setStatus(s); setNeedLogin(false) }).catch(() => {})
  useEffect(() => { load(); const f = () => setNeedLogin(true); window.addEventListener('om-auth', f); return () => window.removeEventListener('om-auth', f) }, [])
  if (needLogin) return <Login onDone={load} />
  const active = SCREEN_OF[r.screen] || r.screen
  const P = { status, param: r.param, q: r.q, reload: load }
  const screens = {
    review: <Review {...P} />, thread: <Thread {...P} />, insights: <Insights {...P} />, orgs: <Orgs {...P} />, org: <Org {...P} />,
    people: <People {...P} />, tasks: <Tasks {...P} />, search: <Search {...P} />, topics: <Topics {...P} />, topic: <Topic {...P} />,
    playbook: <Playbook {...P} />, activity: <Activity {...P} />, settings: <Settings {...P} />, help: <Help {...P} />,
  }
  return <div className="app">
    <nav className="side" aria-label="Main"><div className="brand" style={{ padding: '4px 8px 10px' }}><Logo /> Orcanos Mail</div><NavList active={active} status={status} /></nav>
    <div className="main">
      <div className="topbar">
        <button className="iconbtn menubtn" aria-label="Menu" onClick={() => setDrawer(true)}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16" /></svg></button>
        <div className="brand"><Logo /></div>
        <form className="searchbox" role="search" onSubmit={(e) => { e.preventDefault(); if (q.trim()) go('/search?q=' + encodeURIComponent(q.trim())) }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#6B6580" strokeWidth="2" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>
          <label className="sr" htmlFor="gq">Search mail</label>
          <input id="gq" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search all mail — words, from:, account:" enterKeyHint="search" />
        </form>
      </div>
      {status?.mode === 'fake' && <div className="meta" style={{ textAlign: 'center', padding: '4px 8px', background: '#FFF6E5' }}>Demo data — your real mailbox is not connected.</div>}
      <main className="content">{screens[r.screen] || screens.review}</main>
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
