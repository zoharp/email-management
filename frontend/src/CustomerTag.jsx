import React, { useSyncExternalStore } from 'react'
import { api } from './lib.js'
import { go } from './App.jsx'

// Which customer a conversation is about (R168): its company, a customer's address in To / Cc, or the customer's name in
// the subject. Click = the customer's page. A <span> so it can sit inside a card's clickable header.
export function CustomerTag({ c }) {
  const open = (e) => { e.stopPropagation(); e.preventDefault(); go('/org/' + c.id) }
  return <span role="link" tabIndex={0} className="tag cust" title={'Customer: ' + c.name + ' (open the customer page)'}
    onClick={open} onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && open(e)}>
    <span aria-hidden="true">🏢 </span>{c.name}{c.kind === 'former' ? ' (former)' : ''}</span>
}

// One map for the whole app (/api/thread-customers), loaded after every scan (SyncBar) and when a company changes
// (lib.js `om-crm`).
let map = {}; let seq = 0
const subs = new Set()
let again
export const loadCustomerTags = () => {
  clearTimeout(again); const n = ++seq
  return api('/thread-customers').then((x) => { if (n === seq) { map = x; subs.forEach((f) => f()) } })
    .catch((e) => { if (n === seq && e.message !== 'Sign in required') again = setTimeout(loadCustomerTags, 5000) })
}
window.addEventListener('om-crm', loadCustomerTags)
const subscribe = (f) => { subs.add(f); return () => subs.delete(f) }

export const useThreadCustomers = (id) => useSyncExternalStore(subscribe, () => map[id])

// <CustomerTags id={gmail_thread_id} />; `except` = a company id not to show (on that company's own page).
export function CustomerTags({ id, except }) {
  const list = (useThreadCustomers(id) || []).filter((c) => c.id !== except)
  if (!id || !list.length) return null
  return <>{list.map((c) => <CustomerTag key={c.id} c={c} />)}</>
}
