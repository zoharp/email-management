import React, { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { createPortal } from 'react-dom'
import { api, post, starStyle } from './lib.js'

// Gmail star icon, anywhere a conversation is listed: <Star id={gmail_thread_id} /> (nothing when it has no star).
// One map for the whole app, loaded again after every scan (SyncBar in App.jsx).
// Click a star to change its type or remove it; <Star id toggle /> also shows an empty ☆ to add one, as in Gmail (R144,
// D79; types R147, D80). Picking in the menu is the approval of that one change: it goes through the approved-action path (preview → execute → guard), so it needs the
// same permission as Move to Handled (Settings: Allow Gmail changes + the ALLOW switch), and Activity has Undo.
let stars = {}
const subs = new Set()
let again
// A failed load (server restarting) is tried again by itself; signed out, the next sign-in loads them.
export const loadStars = () => {
  clearTimeout(again)
  return api('/stars').then((x) => { stars = x; subs.forEach((f) => f()) })
    .catch((e) => { if (e.message !== 'Sign in required') again = setTimeout(loadStars, 5000) })
}
const subscribe = (f) => { subs.add(f); return () => subs.delete(f) }
const busy = new Set()
const setStar = (id, label) => { stars = { ...stars }; if (label) stars[id] = label; else delete stars[id]; subs.forEach((f) => f()) }

// The star types the user can pick (Gmail Settings > Stars), as Gmail's ids. YELLOW_STAR is Gmail's default star,
// drawn blue in this account (gmail-api skill), so it is "Blue star"; BLUE_STAR would be a second "Blue star" and is left out.
export const STAR_CHOICES = [['YELLOW_STAR', 'Blue star'], ['ORANGE_STAR', 'Orange star'], ['RED_STAR', 'Red star'],
  ['PURPLE_STAR', 'Purple star'], ['GREEN_STAR', 'Green star'], ['RED_CIRCLE', 'Red bang'], ['YELLOW_CIRCLE', 'Yellow bang'],
  ['ORANGE_CIRCLE', 'Orange guillemet'], ['GREEN_CIRCLE', 'Green check'], ['BLUE_CIRCLE', 'Blue info'], ['PURPLE_CIRCLE', 'Purple question']]

// type: a STAR_CHOICES id, or null = remove the star. Gmail may not take the type: then a plain star there, the type here (D80).
export async function setStarType(id, type) {
  if (busy.has(id)) return
  const was = stars[id]
  busy.add(id)
  setStar(id, type ? STAR_CHOICES.find((c) => c[0] === type)[1] : null)   // at once, as Gmail; put back if Gmail refuses
  try {
    const p = await post('/actions/preview', { items: [{ gmail_thread_id: id, action: type ? 'star' : 'unstar', eligible_message_id: null, star_type: type || undefined }] })
    const r = await post('/actions/execute', { batch_id: p.batch_id, confirm_token: p.confirm_token })
    const bad = (r.items || []).find((x) => x.result !== 'done')
    if (bad) throw new Error(bad.result_detail || bad.result)
  } catch (e) {
    setStar(id, was)
    window.alert('The star was not changed. ' + e.message)
  } finally {
    busy.delete(id)
    loadStars()                                               // what Gmail (or the app, D80) now has
  }
}

function Icon({ label }) {
  const s = starStyle(label)
  return <span className={'star-ico inline' + (s.icon === '★' ? ' is-star' : '')} style={{ '--sc': s.color }} aria-hidden="true">{s.icon}</span>
}

// The menu of star types, next to the star that was clicked. In a portal (lists clip, and stars sit inside buttons);
// React still bubbles its clicks to the row, so they stop here.
function Picker({ id, at, current, close }) {
  const ref = useRef(null)
  useEffect(() => {
    const out = (e) => { if (ref.current && !ref.current.contains(e.target)) close() }
    const esc = (e) => { if (e.key === 'Escape') close() }
    document.addEventListener('mousedown', out); document.addEventListener('keydown', esc)
    window.addEventListener('scroll', close, true)
    ref.current?.querySelector('button')?.focus()
    return () => { document.removeEventListener('mousedown', out); document.removeEventListener('keydown', esc); window.removeEventListener('scroll', close, true) }
  }, [])
  const pick = (t) => { close(); setStarType(id, t) }
  const left = Math.max(8, Math.min(at.left, window.innerWidth - 236))
  const top = at.bottom + 236 > window.innerHeight ? Math.max(8, at.top - 236) : at.bottom + 4
  return createPortal(<div ref={ref} className="star-pick" role="menu" aria-label="Star type" style={{ left, top }}
    onClick={(e) => { e.stopPropagation(); e.preventDefault() }}>
    <div className="star-grid">{STAR_CHOICES.map(([t, name]) => <button key={t} role="menuitemradio" aria-checked={current === name}
      className={current === name ? 'on' : ''} title={name} aria-label={name} onClick={() => pick(t)}><Icon label={name} /></button>)}</div>
    {current && <button className="lnk star-rm" role="menuitem" onClick={() => pick(null)}>Remove star</button>}
    <div className="meta star-note">Changes the star in Gmail.</div>
  </div>, document.body)
}

export default function Star({ id, toggle }) {
  const label = useSyncExternalStore(subscribe, () => stars[id])
  const [at, setAt] = useState(null)
  const s = starStyle(label)
  if (!id || (!s && !toggle)) return null
  // Inside list buttons: a span, so the click opens the star menu and not the conversation
  const click = (e) => { e.preventDefault(); e.stopPropagation(); setAt(at ? null : e.currentTarget.getBoundingClientRect()) }
  const key = (e) => { if (e.key === 'Enter' || e.key === ' ') click(e) }
  const menu = at && <Picker id={id} at={at} current={label} close={() => setAt(null)} />
  if (!s) {
    return <><span className="star-ico inline is-star star-off" role="button" tabIndex={0} aria-label="Add a star" aria-haspopup="menu"
      title="Star (Gmail)" onClick={click} onKeyDown={key}>☆</span>{menu}</>
  }
  return <><span className={'star-ico inline star-btn' + (s.icon === '★' ? ' is-star' : '')} style={{ '--sc': s.color }}
    role="button" tabIndex={0} aria-label={label} aria-haspopup="menu" title={'Gmail: ' + label + ' · click to change or remove'}
    onClick={click} onKeyDown={key}>{s.icon}</span>{menu}</>
}
