import React, { useEffect, useState } from 'react'
import Star from '../Star.jsx'
import { api, post, patch, gmailLink } from '../lib.js'
import { useNav } from '../nav.jsx'
import { go, Hint, Loading } from '../App.jsx'
import { TopicTag } from '../TopicTag.jsx'
import { ChargeTag } from '../ChargeTag.jsx'
import { AddToTopic } from './Topics.jsx'
import { useTopicAdded } from '../topicJobs.js'

// Tasks → Coming up: dates found in mail (delivery, meeting, due, payment, renewal, travel) + reminders added by hand.
// App state only: nothing here changes Gmail or the calendar.
export const KIND = {
  delivery: ['📦', 'Delivery'], meeting: ['📅', 'Meeting'], deadline: ['⏰', 'Due'], payment: ['💳', 'Payment'],
  renewal: ['🔁', 'Renewal'], travel: ['✈️', 'Travel'], other: ['🔔', 'Reminder'],
}
const day = (iso) => { const [y, m, d] = iso.split('-').map(Number); return new Date(y, m - 1, d) }
const fmt = (iso, year) => day(iso).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', ...(year ? { year: 'numeric' } : {}) })
const short = (iso) => day(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
export const when = (r) => (r.end_date ? short(r.start_date) + '–' + short(r.end_date) : short(r.start_date)) + (r.at_time ? ' ' + r.at_time : '')
const span = (r) => (r.end_date ? fmt(r.start_date) + ' – ' + fmt(r.end_date) : fmt(r.start_date)) + (r.at_time ? ' · ' + r.at_time : '')
const addDays = (iso, n) => { const d = day(iso); d.setDate(d.getDate() + n); return [d.getFullYear(), String(d.getMonth() + 1).padStart(2, '0'), String(d.getDate()).padStart(2, '0')].join('-') }

function heading(iso, today) {
  if (iso === today) return 'Today · ' + fmt(iso)
  if (iso === addDays(today, 1)) return 'Tomorrow · ' + fmt(iso)
  return fmt(iso, iso.slice(0, 4) !== today.slice(0, 4))
}

const VIEWS = [['up', 'Coming up'], ['passed', 'Passed'], ['done', 'Done']]

export default function ComingUp({ status }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null); const [v, setV] = useNav('view', 'up')
  const [f, setF] = useState({ title: '', start_date: '', end_date: '', at_time: '', note: '' }); const [msg, setMsg] = useState('')
  const load = () => api('/reminders').then(setD).catch(setErr)
  useEffect(() => { load() }, [])
  const today = d?.today
  const items = (d?.items || []).filter((r) => {
    const last = r.end_date || r.start_date
    if (v === 'done') return r.status === 'done'
    if (r.status !== 'open') return false
    return v === 'up' ? last >= today : last < today
  })
  if (v === 'passed' || v === 'done') items.reverse()
  // Group by the day it starts; a window still running (delivery Dec 4–8) sits under Today
  const groups = []
  for (const r of items) {
    const k = v === 'up' && r.start_date < today ? today : r.start_date
    const g = groups[groups.length - 1]
    if (g && g.k === k) g.rows.push(r); else groups.push({ k, rows: [r] })
  }
  const act = (p) => p.then(load).catch((e) => setMsg(e.message))
  const set = (r, body) => act(patch('/reminders/' + r.id, body))
  const add = (e) => {
    e.preventDefault()
    if (!f.title.trim() || !f.start_date) { setMsg('Add a title and a date.'); return }
    setMsg('')
    act(post('/reminders', f).then(() => setF({ title: '', start_date: '', end_date: '', at_time: '', note: '' })))
  }
  return <div className="stack">
    <Hint id="comingup">Dates found in your mail (deliveries, meetings, due dates, bills, renewals, trips) and reminders you add. Click a title or <b>Open email</b> to read the email it came from. Nothing changes in Gmail.</Hint>
    <form className="card stack" style={{ gap: 8 }} onSubmit={add} aria-label="Add a reminder">
      <div className="row">
        <label className="sr" htmlFor="rt">Reminder</label>
        <input id="rt" className="inp" style={{ flex: '1 1 220px' }} placeholder="Add a reminder, e.g. Laptop delivery: be home" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
        <input className="inp" style={{ width: 160 }} type="date" value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} aria-label="Date" />
        <input className="inp" style={{ width: 160 }} type="date" value={f.end_date} min={f.start_date} onChange={(e) => setF({ ...f, end_date: e.target.value })} aria-label="Until (optional)" title="Until (optional, for a window like a delivery)" />
        <input className="inp" style={{ width: 110 }} placeholder="Time" value={f.at_time} onChange={(e) => setF({ ...f, at_time: e.target.value })} aria-label="Time (optional)" />
      </div>
      <div className="row">
        <input className="inp" style={{ flex: '1 1 220px' }} placeholder="Note (optional)" value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} aria-label="Note" />
        <button className="btn">Add reminder</button>
      </div>
      {msg && <div className="err">{msg}</div>}
    </form>
    <div className="between" style={{ alignItems: 'center' }}>
      <div className="pills">{VIEWS.map(([k, l]) => <button key={k} className={'pill' + (v === k ? ' on' : '')} onClick={() => setV(k)}>{l}</button>)}</div>
      <button className="lnk" onClick={() => act(post('/reminders/find-again', {}))} title="Read all saved mail again for dates">Find again</button>
    </div>
    {!d ? <Loading err={err} /> : items.length === 0 ? <div className="empty">{v === 'up' ? 'Nothing coming up.' : 'Nothing here.'}</div> :
      groups.map((g) => <div key={g.k} className="stack" style={{ gap: 6 }}>
        <div className="h2" style={{ fontSize: 14, fontWeight: 700, marginTop: 6 }}>{v === 'up' ? heading(g.k, today) : fmt(g.k, true)}</div>
        {g.rows.map((r) => <Row key={r.id} r={r} today={today} set={set} act={act} reload={load} account={status?.email} />)}
      </div>)}
  </div>
}

const KIND_HELP = {
  delivery: 'a delivery window', meeting: 'a meeting or call', deadline: 'something due', payment: 'a payment or bill',
  renewal: 'a renewal or expiry', travel: 'a trip or booking', other: 'a reminder',
}
const sentOn = (ms) => new Date(ms).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })

function Person({ p }) {
  if (!p) return null
  return p.person_id ? <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 'inherit' }} title={p.email}
    onClick={(e) => { e.stopPropagation(); go('/person/' + p.person_id) }}>{p.name}</button> : <span title={p.email}>{p.name}</span>
}

function Row({ r, today, set, act, reload, account }) {
  const [edit, setEdit] = useState(false); const [more, setMore] = useState(false); const [addTopic, setAddTopic] = useState(false)
  useTopicAdded(r.gmail_thread_id, reload)
  const topics = r.topics || []
  const [icon, label] = KIND[r.kind] || KIND.other
  const late = (r.end_date || r.start_date) < today && r.status === 'open'
  const tid = r.gmail_thread_id
  const open = () => tid && go('/thread/' + tid)
  const people = r.people || []
  return <div id={'rem-' + r.id} className="card stack" style={{ gap: 6 }}>
    <div className="between" style={{ alignItems: 'flex-start', gap: 10 }}>
      <span>{tid && <Star id={tid} />}<span aria-hidden="true">{icon}</span>{' '}
        {tid ? <button className="subj" style={{ fontSize: 15 }} onClick={open} title="Open the email">{r.title}</button> : <b>{r.title}</b>}
        {r.source === 'manual' && <span className="tag" style={{ marginLeft: 6 }}>added by you</span>}
        {r.charge && <span style={{ marginLeft: 8 }}><ChargeTag c={r.charge} /></span>}
        </span>
      <span className="wt-side">{topics.length > 0 && <span className="topic-tags">{topics.map((t) => <TopicTag key={t.key} t={t} />)}</span>}
        <span className="meta" style={{ whiteSpace: 'nowrap', ...(late ? { color: '#b3261e', fontWeight: 600 } : {}) }}>{span(r)}</span></span>
    </div>
    {r.gist && <div>{r.gist}</div>}
    {(r.sender || r.from_me || people.length > 0) && <div className="meta">
      {r.from_me ? 'You wrote' : <>From <Person p={r.sender} /></>}
      {people.length > 0 && <> to {people.map((p, i) => <React.Fragment key={p.email}>{i ? ', ' : ''}<Person p={p} /></React.Fragment>)}</>}
      {r.sent_ms ? ' · ' + sentOn(r.sent_ms) : ''}{r.message_count > 1 ? ` · ${r.message_count} emails` : ''}
    </div>}
    {r.note && (r.source === 'found'
      ? <div className="meta" style={{ borderLeft: '3px solid #ddd', paddingLeft: 8 }}>
          Found as {KIND_HELP[r.kind] || 'a date'} in these words: “{r.note}”</div>
      : <div className="meta">{r.note}</div>)}
    {edit && <div className="row">
      <input className="inp" style={{ width: 160 }} type="date" defaultValue={r.start_date} onChange={(e) => e.target.value && set(r, { start_date: e.target.value })} aria-label="Date" />
      <input className="inp" style={{ width: 160 }} type="date" defaultValue={r.end_date || ''} min={r.start_date} onChange={(e) => set(r, { end_date: e.target.value })} aria-label="Until" />
      <input className="inp" style={{ width: 110 }} placeholder="Time" defaultValue={r.at_time || ''} onBlur={(e) => e.target.value !== (r.at_time || '') && set(r, { at_time: e.target.value })} aria-label="Time" />
      <input className="inp" style={{ flex: '1 1 200px' }} defaultValue={r.title} onBlur={(e) => e.target.value.trim() && e.target.value !== r.title && set(r, { title: e.target.value })} aria-label="Title" />
    </div>}
    <div className="row" style={{ gap: 10, alignItems: 'center' }}>
      {tid && <button className="btn2 small" onClick={open}>Open email</button>}
      {tid && <a className="lnk" href={gmailLink(account, tid)} target="_blank" rel="noopener" style={{ textDecoration: 'none' }}>Open in Gmail</a>}
      {r.task_id ? <button className="lnk" onClick={() => go('/tasks/' + r.task_id)}>Open task ✓</button>
        : <button className="lnk" onClick={() => act(post('/reminders/' + r.id + '/task', {}))} title="Adds a task due on this day to your Tasks">Make it a task</button>}
      {r.status === 'open' ? <button className="lnk" onClick={() => set(r, { status: 'done' })} title="Mark as handled">Done</button>
        : <button className="lnk" onClick={() => set(r, { status: 'open' })}>Reopen</button>}
      {r.status === 'open' && <button className="lnk" onClick={() => set(r, { status: 'dismissed' })} title="Not a real date — hide it">Not a reminder</button>}
      {tid && <button className="lnk" onClick={() => setAddTopic(true)}>Add to topic</button>}
      <button className="lnk" onClick={() => setMore(!more)} aria-expanded={more}>{more ? 'Less' : 'More…'}</button>
    </div>
    {more && <div className="row" style={{ gap: 10 }}>
      <button className="lnk" onClick={() => setEdit(!edit)}>{edit ? 'Close' : 'Change date or title'}</button>
      {r.source === 'found' && r.from_domain && r.status === 'open' && <button className="lnk" onClick={() => act(post('/reminders/' + r.id + '/skip', {}))}
        title={`Stop finding ${label.toLowerCase()} dates in mail from ${r.from_domain}`}>Don't find {label.toLowerCase()} dates from {r.from_domain}</button>}
    </div>}
    {addTopic && <AddToTopic thread={tid} subject={r.thread_subject || r.title} current={topics.map((t) => t.key)} onClose={() => setAddTopic(false)} onDone={reload} />}
  </div>
}

// Review card: "Remind me on…" — add a reminder for this conversation by hand
export function RemindLink({ item, title }) {
  const [open, setOpen] = useState(false); const [date, setDate] = useState(''); const [done, setDone] = useState(null)
  if (done) return <button className="lnk" onClick={() => go('/tasks/coming')}>Reminder {short(done)} ✓</button>
  if (!open) return <button className="lnk" onClick={() => setOpen(true)}>Remind me</button>
  return <span className="row" style={{ gap: 6 }}>
    <input className="inp" type="date" style={{ width: 150, minHeight: 32 }} value={date} onChange={(e) => setDate(e.target.value)} aria-label="Remind me on" autoFocus />
    <button className="btn2" style={{ minHeight: 32 }} disabled={!date} onClick={() => post('/reminders', { title, start_date: date, gmail_thread_id: item.gmail_thread_id }).then(() => setDone(date))}>Save</button>
    <button className="lnk" onClick={() => setOpen(false)}>Cancel</button>
  </span>
}
