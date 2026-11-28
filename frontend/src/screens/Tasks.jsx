import React, { useEffect, useState } from 'react'
import { api, post, patch } from '../lib.js'
import { go, Hint, Loading } from '../App.jsx'

const FILTERS = [['open', 'Open'], ['today', 'Due today'], ['overdue', 'Overdue'], ['waiting', 'Waiting on others'], ['done', 'Done']]

export default function Tasks({ status }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null); const [f, setF] = useState('open')
  const [title, setTitle] = useState(''); const [prio, setPrio] = useState('P2'); const [due, setDue] = useState('')
  const load = () => api('/tasks').then(setD).catch(setErr)
  useEffect(() => { load() }, [])
  const today = status?.today
  const rows = (d || []).filter((k) => {
    const open = k.status === 'Open' || k.status === 'Waiting'
    if (f === 'open') return open
    if (f === 'today') return open && k.due_date === today
    if (f === 'overdue') return open && k.due_date && k.due_date < today
    if (f === 'waiting') return k.status === 'Waiting'
    return k.status === 'Done' || k.status === 'Canceled'
  })
  const set = (k, field, v) => patch('/tasks/' + k.id, { [field]: v }).then(load)
  return <div className="stack">
    <h1 className="h1">Tasks</h1>
    <Hint id="tasks">Tasks stay open after the email is handled. <b>P1</b> urgent, <b>P2</b> important, <b>P3</b> routine. Set <b>Waiting</b> when someone else owes the next step.</Hint>
    <form className="card row" onSubmit={(e) => { e.preventDefault(); if (!title.trim()) return; post('/tasks', { title, priority: prio, due_date: due || null }).then(() => { setTitle(''); setDue(''); load() }) }}>
      <label className="sr" htmlFor="nt">New task</label><input id="nt" className="inp" style={{ flex: '1 1 220px' }} placeholder="New task" value={title} onChange={(e) => setTitle(e.target.value)} />
      <select className="sel" value={prio} onChange={(e) => setPrio(e.target.value)} aria-label="Priority"><option>P1</option><option>P2</option><option>P3</option></select>
      <input className="inp" style={{ width: 160 }} type="date" value={due} onChange={(e) => setDue(e.target.value)} aria-label="Due date" />
      <button className="btn">Add</button>
    </form>
    <div className="pills">{FILTERS.map(([k, l]) => <button key={k} className={'pill' + (f === k ? ' on' : '')} onClick={() => setF(k)}>{l}</button>)}</div>
    {!d ? <Loading err={err} /> : rows.length === 0 ? <div className="empty">No tasks here.</div> : rows.map((k) => {
      const late = k.due_date && k.due_date < today && (k.status === 'Open' || k.status === 'Waiting')
      return <div key={k.id} className="card stack" style={{ gap: 6 }}>
        <div className="between" style={{ alignItems: 'center' }}><span><span className={k.priority}>{k.priority}</span> <b>{k.title}</b></span>
          <span className="meta" style={late ? { color: '#b3261e', fontWeight: 600 } : {}}>{k.due_date ? (late ? 'Overdue · ' : 'Due ') + k.due_date : 'No date'}</span></div>
        {k.next_action && <div className="meta">Next: {k.next_action}</div>}
        <div className="meta">{k.org || ''}{k.thread_subject ? <> · <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => go('/thread/' + k.gmail_thread_id)}>{k.thread_subject}</button></> : null}</div>
        <div className="row">
          <select className="sel" value={k.status} onChange={(e) => set(k, 'status', e.target.value)} aria-label="Status">{['Open', 'Waiting', 'Done', 'Canceled'].map((s) => <option key={s}>{s}</option>)}</select>
          <select className="sel" value={k.priority} onChange={(e) => set(k, 'priority', e.target.value)} aria-label="Priority">{['P1', 'P2', 'P3'].map((s) => <option key={s}>{s}</option>)}</select>
          <input className="inp" style={{ width: 160 }} type="date" value={k.due_date || ''} onChange={(e) => set(k, 'due_date', e.target.value)} aria-label="Due date" />
          <input className="inp" style={{ width: 160 }} placeholder="Waiting on" defaultValue={k.waiting_on || ''} onBlur={(e) => e.target.value !== (k.waiting_on || '') && set(k, 'waiting_on', e.target.value)} aria-label="Waiting on" />
        </div>
      </div>
    })}
  </div>
}
