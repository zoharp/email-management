import React, { useSyncExternalStore } from 'react'
import { api } from './lib.js'
import { go } from './App.jsx'
import { CustomerTags, useThreadCustomers } from './CustomerTag.jsx'
import { RoleTag, useThreadRole } from './RoleTag.jsx'

// A topic's label. The color follows the topic's id, so it is the same on every card and survives a rename.
export function TopicTag({ t }) {
  return <button className={'tag topic tc' + (t.id % 8)} title={'Topic: ' + t.title + ' (open)'} onClick={(e) => { e.stopPropagation(); go('/topic/' + t.key) }}>{t.icon && <span aria-hidden="true">{t.icon} </span>}{t.title}</button>
}

// The topics of a conversation, wherever it is listed: <TopicTags id={gmail_thread_id} /> (nothing when it has none).
// One map for the whole app, loaded after every scan (SyncBar) and whenever topics change (lib.js `om-topics`).
let map = {}; let seq = 0
const subs = new Set()
let again
export const loadTopicTags = () => {
  clearTimeout(again); const n = ++seq       // an older, slower answer never replaces a newer one
  return api('/thread-topics').then((x) => { if (n === seq) { map = x; subs.forEach((f) => f()) } })
    .catch((e) => { if (n === seq && e.message !== 'Sign in required') again = setTimeout(loadTopicTags, 5000) })
}
window.addEventListener('om-topics', loadTopicTags)
const subscribe = (f) => { subs.add(f); return () => subs.delete(f) }

// The topics of one conversation, kept up to date (e.g. the keys an Add to topic dialog shows as Added ✓)
export const useThreadTopics = (id) => useSyncExternalStore(subscribe, () => map[id])
// The whole map { gmail_thread_id: [topic, …] } (Review's topic filter, R179)
export const useTopicMap = () => useSyncExternalStore(subscribe, () => map)

// To me / Cc (RoleTag.jsx, R173) comes first, unless `role={false}`; then the customer tag (CustomerTag.jsx), unless
// `customers={false}`; `except` hides one company (its own page).
export function TopicTags({ id, customers = true, except, role = true }) {
  const list = useThreadTopics(id)
  const cs = useThreadCustomers(id)
  const r = useThreadRole(id)
  const hasC = customers && (cs || []).some((c) => c.id !== except)
  const hasR = role && !!r
  if (!id || (!list?.length && !hasC && !hasR)) return null
  return <span className="topic-tags">{hasR && <RoleTag role={r} />}{hasC && <CustomerTags id={id} except={except} />}{(list || []).map((t) => <TopicTag key={t.key} t={t} />)}</span>
}
