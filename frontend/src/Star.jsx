import React, { useSyncExternalStore } from 'react'
import { api, starStyle } from './lib.js'

// Gmail star icon, anywhere a conversation is listed: <Star id={gmail_thread_id} /> (nothing when it has no star).
// One map for the whole app, loaded again after every scan (SyncBar in App.jsx).
let stars = {}
const subs = new Set()
export const loadStars = () => api('/stars').then((x) => { stars = x; subs.forEach((f) => f()) }).catch(() => {})
const subscribe = (f) => { subs.add(f); return () => subs.delete(f) }

export default function Star({ id }) {
  const label = useSyncExternalStore(subscribe, () => stars[id])
  const s = starStyle(label)
  if (!s) return null
  return <span className={'star-ico inline' + (s.icon === '★' ? ' is-star' : '')} style={{ '--sc': s.color }}
    role="img" aria-label={label} title={'Gmail: ' + label}>{s.icon}</span>
}
