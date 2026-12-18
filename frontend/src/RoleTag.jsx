import React, { useSyncExternalStore } from 'react'
import { api } from './lib.js'

// Was I in To or only in Cc (R173)? To = written to me (more important), Cc = for my information,
// other = a group / list address or Bcc. On every listed conversation (inside TopicTags) and on each email of a conversation.
const SHOW = {
  to: ['To me', 'role-to', 'You are in To: this email is written to you.'],
  cc: ['Cc', 'role-cc', 'You are only in Cc: for your information.'],
  other: ['Group', 'role-other', 'Not to you by name: it reached you through a group or list address, or Bcc.'],
}
export function RoleTag({ role }) {
  const s = SHOW[role]
  return s ? <span className={'tag ' + s[1]} title={s[2]}>{s[0]}</span> : null
}

// One map for the whole app (/api/thread-roles): the newest email you got in each conversation. Loaded after every scan (SyncBar).
let map = {}; let seq = 0
const subs = new Set()
let again
export const loadRoleTags = () => {
  clearTimeout(again); const n = ++seq
  return api('/thread-roles').then((x) => { if (n === seq) { map = x; subs.forEach((f) => f()) } })
    .catch((e) => { if (n === seq && e.message !== 'Sign in required') again = setTimeout(loadRoleTags, 5000) })
}
const subscribe = (f) => { subs.add(f); return () => subs.delete(f) }
export const useThreadRole = (id) => useSyncExternalStore(subscribe, () => map[id])
