// Where the user has been: Back (always the previous screen) and the breadcrumb (D57).
// Every browser history entry carries an id (history.state.om), and `trail` lists those entries in order, so Back, the
// browser's / phone's own back button and the breadcrumb always agree. The trail survives a reload (sessionStorage).
// What was on the screen (tab, filters, open cards, typed text: useNav) and the scroll position are kept in memory.
import React, { useEffect, useRef, useState, useSyncExternalStore } from 'react'

const KEY = 'om-trail'
const newId = () => Math.random().toString(36).slice(2, 10)
const path = () => window.location.hash.slice(1) || '/home'
const kept = {}        // id -> { useNav key: value }
const scrolls = {}     // id -> scrollY
let trail = []; let cur = 0; let version = 0
const subs = new Set()
const save = () => { try { sessionStorage.setItem(KEY, JSON.stringify(trail)) } catch {} }
const changed = () => { version += 1; save(); subs.forEach((f) => f()) }
const entry = (p) => ({ id: newId(), path: p, title: '' })
const stamp = (e) => window.history.replaceState({ om: e.id }, '', window.location.pathname + window.location.search + '#' + e.path)
const find = () => trail.findIndex((e) => e.id === window.history.state?.om)

function boot() {
  window.history.scrollRestoration = 'manual'   // the app puts the scroll back once the screen's data is there
  try { const t = JSON.parse(sessionStorage.getItem(KEY)); trail = Array.isArray(t) ? t : [] } catch { trail = [] }
  cur = find()
  if (cur < 0) { trail = [entry(path())]; cur = 0; stamp(trail[0]) }   // new tab, pasted link, back from Google sign-in
  save()
}

let stopRestore = () => {}
function restoreScroll(y) {
  stopRestore()
  window.scrollTo(0, y)
  if (!y) return
  const until = Date.now() + 4000; let on = true
  const ends = ['wheel', 'touchstart', 'keydown', 'mousedown']
  stopRestore = () => { on = false; ends.forEach((n) => window.removeEventListener(n, stopRestore)) }
  ends.forEach((n) => window.addEventListener(n, stopRestore, { passive: true }))
  const tick = () => {
    if (!on) return
    const room = document.documentElement.scrollHeight - window.innerHeight
    if (room >= y - 2 || Date.now() > until) { window.scrollTo(0, y); return stopRestore() }
    requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
}

// popstate and hashchange both land here; the second one finds nothing new.
function sync() {
  const i = find()
  if (i === cur) return
  if (trail[cur]) scrolls[trail[cur].id] = window.scrollY   // the old screen is still in the page
  if (i >= 0) { cur = i; changed(); restoreScroll(scrolls[trail[i].id] || 0) }
  else {                                                     // a link, go() or a typed address: one step forward
    const e = entry(path())
    trail = [...trail.slice(0, cur + 1), e]; cur = trail.length - 1
    stamp(e); changed(); restoreScroll(0)
  }
}
boot()
window.addEventListener('popstate', sync)
window.addEventListener('hashchange', sync)

export const go = (p) => { window.location.hash = p }
export const back = () => { if (cur > 0) window.history.back() }
// The screen we are on no longer exists (deleted or renamed): replace it, so Back never opens it again.
export function leaveTo(p) {
  if (trail[cur - 1]?.path === p) return window.history.back()
  trail = trail.slice(); trail[cur] = entry(p)
  stamp(trail[cur]); changed(); restoreScroll(0)
}
export function useTrail() {
  useSyncExternalStore((f) => { subs.add(f); return () => subs.delete(f) }, () => version)
  return { trail, cur, entry: trail[cur] }
}
// useState that comes back as you left it when Back returns to this screen. `key` is unique within a screen.
export function useNav(key, init) {
  const id = useRef(null); if (id.current === null) id.current = trail[cur].id
  const [v, setV] = useState(() => {
    const k = kept[id.current]
    return k && key in k ? k[key] : typeof init === 'function' ? init() : init
  })
  useEffect(() => { (kept[id.current] ||= {})[key] = v }, [v])
  return [v, setV]
}
// The name of this screen in the breadcrumb (subject, company, person...), once it is loaded.
export function useTitle(title) {
  const id = useRef(null); if (id.current === null) id.current = trail[cur].id
  useEffect(() => {
    const e = trail.find((x) => x.id === id.current)
    if (e && title && e.title !== title) { e.title = title; changed() }
  }, [title])
}

const NAMES = {
  home: 'Home', review: 'Review', insights: 'Insights', tasks: 'Tasks', assistant: 'My assistant', search: 'Search', orgs: 'Customers', prospects: 'Prospects', people: 'People',
  peoplestats: 'People dashboard', topics: 'Topics', sources: 'Data sources', playbook: 'Playbook', activity: 'Activity', usage: 'Claude usage', settings: 'Settings',
  help: 'Help', releases: 'Release notes', thread: 'Conversation', org: 'Company', person: 'Person', topic: 'Topic', knowledge: 'Knowledge page',
}
function label(e) {
  if (e.title) return e.title
  const [p, qs] = e.path.split('?'); const [, s, param] = p.split('/')
  if (s === 'tasks' && param === 'coming') return 'Coming up'
  if (s === 'search') return 'Search: ' + (new URLSearchParams(qs || '').get('q') || '')
  return NAMES[s] || 'Home'
}
const jump = (i) => { if (i !== cur) window.history.go(i - cur) }

export function BackBar() {
  const { trail: t, cur: c, entry: e } = useTrail()
  const [all, setAll] = useState(false)
  useEffect(() => { setAll(false) }, [e.id])
  const first = Math.max(0, c - 3)
  const prev = c > 0 ? label(t[c - 1]) : null
  return <div className="backbar">
    <button className="backbtn" onClick={back} disabled={!prev} aria-label={prev ? 'Back to ' + prev : 'Back'} title={prev ? 'Back to ' + prev : 'This is the first screen you opened'}>
      <span aria-hidden="true">←</span> Back</button>
    <nav className={'crumbs' + (all ? ' all' : '')} aria-label="Your path">
      <ol>
        {!all && c > 1 && <li className={'crumbmore' + (first > 0 ? '' : ' narrow')}><button className="lnk" onClick={() => setAll(true)} aria-label="Show the whole path" title="Show the whole path">…</button></li>}
        {t.slice(0, c + 1).map((x, i) => (!all && i < first) ? null
          : <li key={x.id} className={i === c ? 'here' : i === c - 1 ? 'prev' : 'older'}>
            {i === c ? <span aria-current="page" title={label(x)}>{label(x)}</span>
              : <button className="lnk" title={label(x)} onClick={() => jump(i)}>{label(x)}</button>}</li>)}
        {all && <li className="crumbless"><button className="lnk" onClick={() => setAll(false)}>Show less</button></li>}
      </ol>
    </nav>
  </div>
}
