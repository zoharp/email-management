import React, { useEffect, useState } from 'react'
import { api, fmtDate } from './lib.js'
import { go } from './App.jsx'
import TaskNote from './TaskNote.jsx'

const MADE = [['review:', 'from Review'], ['follow:', 'as a follow-up'], ['assistant:', 'by My assistant'], ['reminder', 'from Coming up']]
const day = (iso) => fmtDate(Date.parse(iso), true)

// Everything about one task, editable in place: each field saves when you leave it. App only, never Gmail.
export default function TaskDetails({ task: k, set, reload }) {
  const [team, setTeam] = useState([])
  useEffect(() => { api('/handling/options').then((o) => setTeam(o.people || [])).catch(() => {}) }, [])
  const field = (f, label, ph, list) => <label className="lbl" style={{ flex: '1 1 220px', margin: 0 }}>{label}
    <input className="inp" dir="auto" key={f + (k[f] || '')} list={list} placeholder={ph} defaultValue={k[f] || ''}
      onKeyDown={(e) => e.key === 'Enter' && e.target.blur()}
      onBlur={(e) => {
        const v = e.target.value.trim()
        if (f === 'title' && !v) { e.target.value = k.title; return }   // a task always has a title
        if (v !== (k[f] || '')) set(k, f, v)
      }} /></label>
  const made = MADE.find(([p]) => (k.dedup_key || '').startsWith(p))
  return <div className="stack task-details" style={{ gap: 8 }}>
    <div className="row">{field('title', 'Task', 'What to do')}{field('owner', 'Assign to', 'e.g. Nancy, Nikunj', 'task-team-' + k.id)}</div>
    <datalist id={'task-team-' + k.id}>{team.map((p) => <option key={p} value={p} />)}</datalist>
    <div className="row">{field('next_action', 'Next step', 'What happens next')}{field('waiting_on', 'Waiting on', 'Who owes the next step')}</div>
    <div><div className="lbl">Note</div><TaskNote task={k} onSaved={reload} /></div>
    <div className="meta">Created {day(k.created_at)}{made ? ' ' + made[1] : ''} · Changed {day(k.updated_at)}</div>
    <div className="row">{k.gmail_thread_id && <button className="btn2" onClick={() => go('/thread/' + k.gmail_thread_id)}>Open email</button>}
      {k.org_id && <button className="btn2" onClick={() => go('/org/' + k.org_id)}>Open {k.org || 'company'}</button>}</div>
  </div>
}
