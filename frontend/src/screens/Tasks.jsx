import React, { useEffect, useRef, useState } from 'react'
import TaskNote from '../TaskNote.jsx'
import TaskDetails from '../TaskDetails.jsx'
import Star from '../Star.jsx'
import { TopicTag, TopicTags, useThreadTopics } from '../TopicTag.jsx'
import { AddToTopic } from './Topics.jsx'
import { CustomerTag } from '../CustomerTag.jsx'
import { api, post, patch, fmtDate, fmtAgo } from '../lib.js'
import { useNav } from '../nav.jsx'
import { go, Hint, Loading, Prio } from '../App.jsx'
import { saveTask } from '../taskDone.js'
import ComingUp from './ComingUp.jsx'

const FILTERS = [['open', 'Open'], ['today', 'Due today'], ['overdue', 'Overdue'], ['waiting', 'Waiting on others'], ['done', 'Done']]

export default function Tasks(props) {
  const coming = props.param === 'coming'
  return <div className="stack">
    <h1 className="h1">Tasks</h1>
    <div className="pills" role="tablist" aria-label="Tasks or Coming up">
      <button role="tab" aria-selected={!coming} className={'pill' + (!coming ? ' on' : '')} onClick={() => go('/tasks')}>Tasks</button>
      <button role="tab" aria-selected={coming} className={'pill' + (coming ? ' on' : '')} onClick={() => go('/tasks/coming')}>Coming up</button>
    </div>
    {coming ? <ComingUp status={props.status} /> : <TaskList {...props} />}
  </div>
}

function TaskList({ status, param }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null); const [f, setF] = useNav('filter', 'open')
  const [title, setTitle] = useState(''); const [prio, setPrio] = useState('P2'); const [due, setDue] = useState('')
  const load = () => api('/tasks').then(setD).catch(setErr)
  useEffect(() => { load() }, [])
  // #/tasks/<id> (from Review "Open task"): that task is shown whatever the filter, highlighted and scrolled to
  const [seen, setSeen] = useNav('seen', false); const back = useRef(seen); useEffect(() => { setSeen(true) }, [])   // Back keeps your own scroll
  const focus = param ? Number(param) : null
  useEffect(() => { if (focus && d && !back.current) document.getElementById('task-' + focus)?.scrollIntoView({ block: 'center' }) }, [focus, !!d])
  const today = status?.today
  const inFilter = (k, flt) => {
    const open = k.status === 'Open' || k.status === 'Waiting'
    if (flt === 'open') return open
    if (flt === 'today') return open && k.due_date === today
    if (flt === 'overdue') return open && !!k.due_date && k.due_date < today
    if (flt === 'waiting') return k.status === 'Waiting'
    return k.status === 'Done' || k.status === 'Canceled'
  }
  const rows = (d || []).filter((k) => k.id === focus || inFilter(k, f))
  const count = (flt) => (d || []).filter((k) => inFilter(k, flt)).length
  const set = (k, field, v) => { setSaveErr(null); return saveTask(patch, k, k.gmail_thread_id, field, v).then(load).catch((e) => { load(); setSaveErr({ id: k.id, text: e.message.startsWith('Task done') ? e.message : 'Not saved: ' + e.message }) }) }
  const [saveErr, setSaveErr] = useState(null)
  const [open, setOpen] = useNav('open', focus ? [focus] : [])   // tasks with Details open; one opened from elsewhere starts open
  useEffect(() => { if (focus && !back.current) setOpen((o) => (o.includes(focus) ? o : [...o, focus])) }, [focus])
  const toggle = (id) => setOpen((o) => (o.includes(id) ? o.filter((x) => x !== id) : [...o, id]))
  return <div className="stack">
    <Hint id="tasks">Tasks stay open after the email is handled. <b>＋</b> next to the date files a task under a topic, with or without an email. <b>P1</b> urgent, <b>P2</b> important, <b>P3</b> routine. Set <b>Waiting</b> when someone else owes the next step. Tick <b>Move to Handled when done</b> to file the email when you finish.</Hint>
    <form className="card row" onSubmit={(e) => { e.preventDefault(); if (!title.trim()) return; post('/tasks', { title, priority: prio, due_date: due || null }).then(() => { setTitle(''); setDue(''); load() }) }}>
      <label className="sr" htmlFor="nt">New task</label><input id="nt" className="inp" style={{ flex: '1 1 220px' }} placeholder="New task" value={title} onChange={(e) => setTitle(e.target.value)} />
      <select className="sel" value={prio} onChange={(e) => setPrio(e.target.value)} aria-label="Priority"><option>P1</option><option>P2</option><option>P3</option></select>
      <input className="inp" style={{ width: 160 }} type="date" value={due} onChange={(e) => setDue(e.target.value)} aria-label="Due date" />
      <button className="btn">Add</button>
    </form>
    <div className="pills">{FILTERS.map(([k, l]) => <button key={k} className={'pill' + (f === k ? ' on' : '')} onClick={() => setF(k)}>{l}{d ? <span style={{ marginLeft: 6, fontWeight: 700, opacity: 0.85 }}>{count(k)}</span> : null}</button>)}</div>
    {!d ? <Loading err={err} /> : rows.length === 0 ? <div className="empty">No tasks here.</div> : rows.map((k) => {
      const late = k.due_date && k.due_date < today && (k.status === 'Open' || k.status === 'Waiting')
      return <div key={k.id} id={'task-' + k.id} className={'card stack' + (k.id === focus ? ' sel' : '')} style={{ gap: 6 }}>
        <div className="between" style={{ alignItems: 'center' }}><span><Prio p={k.priority} knot={(k.status === 'Open' || k.status === 'Waiting') && k.title} /> <button className="lnk" style={{ padding: 0, minHeight: 0, textAlign: 'left', whiteSpace: 'normal', color: 'inherit', font: 'inherit', fontWeight: 700 }} onClick={() => toggle(k.id)}>{k.title}</button></span>
          <span className="wt-side"><TaskTopics k={k} reload={load} /><span className="meta" style={late ? { color: '#b3261e', fontWeight: 600 } : {}}>{k.due_date ? (late ? 'Overdue · ' : 'Due ') + k.due_date : 'No date'}</span></span></div>
        {!open.includes(k.id) && k.owner && <div className="meta">Assigned to <b>{k.owner}</b></div>}
        {!open.includes(k.id) && k.next_action && <div className="meta">Next: {k.next_action}</div>}
        <div className="meta">{k.thread_subject ? <><button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => go('/thread/' + k.gmail_thread_id)}><Star id={k.gmail_thread_id} />{k.thread_subject}</button></> : null}{k.thread_last_ms ? <span title={fmtDate(k.thread_last_ms, true)}>{k.thread_subject ? ' · ' : ''}Last email {fmtDate(k.thread_last_ms)} ({fmtAgo(k.thread_last_ms)})</span> : null}</div>
        <div className="row">
          <select className="sel" value={k.status} onChange={(e) => set(k, 'status', e.target.value)} aria-label="Status">{['Open', 'Waiting', 'Done', 'Canceled'].map((s) => <option key={s}>{s}</option>)}</select>
          <select className="sel" value={k.priority} onChange={(e) => set(k, 'priority', e.target.value)} aria-label="Priority">{['P1', 'P2', 'P3'].map((s) => <option key={s}>{s}</option>)}</select>
          <input className="inp" style={{ width: 160 }} type="date" value={k.due_date || ''} onChange={(e) => set(k, 'due_date', e.target.value)} aria-label="Due date" />
          {!open.includes(k.id) && <input className="inp" style={{ width: 160 }} placeholder="Waiting on" key={k.waiting_on || ''} defaultValue={k.waiting_on || ''} onBlur={(e) => e.target.value !== (k.waiting_on || '') && set(k, 'waiting_on', e.target.value)} aria-label="Waiting on" />}
          {k.gmail_thread_id && <label className="row meta" style={{ gap: 4 }} title="When you mark this task Done, its email moves to 0. Handled"><input type="checkbox" checked={!!k.move_handled} onChange={(e) => set(k, 'move_handled', e.target.checked)} /> Move to Handled when done</label>}
          <button className="btn2" aria-expanded={open.includes(k.id)} onClick={() => toggle(k.id)}>{open.includes(k.id) ? 'Hide details' : 'Details'}</button>
        </div>
        {open.includes(k.id) ? <TaskDetails task={k} set={set} reload={load} /> : <TaskNote task={k} onSaved={load} />}
        {saveErr?.id === k.id && <div className="err">{saveErr.text}</div>}
      </div>
    })}
  </div>
}

// The task's topics (R170): the task's company as a clickable 🏢 tag, its email's topics (and customer), or for a task with no email the topics kept on the task.
// ＋ Topic: a task with an email puts the conversation in the topic (as Add to topic on the email); without one, the task.
function TaskTopics({ k, reload }) {
  const [add, setAdd] = useState(false)
  const gid = k.gmail_thread_id
  const have = useThreadTopics(gid)
  const current = (gid ? have || [] : k.topics || []).map((t) => t.key)
  return <>
    {k.org_id && k.org ? <span className="topic-tags"><CustomerTag c={{ id: k.org_id, name: k.org }} /></span> : null}
    {gid ? <TopicTags id={gid} except={k.org_id || undefined} /> : (k.topics || []).length > 0 && <span className="topic-tags">{k.topics.map((t) => <TopicTag key={t.key} t={t} />)}</span>}
    <button className="tag-add" aria-label="Add to topic" title={gid ? 'Add the email of this task to a topic' : 'Add this task to a topic'} onClick={() => setAdd(true)}>＋</button>
    {add && <AddToTopic thread={gid || undefined} task={gid ? undefined : k.id} subject={k.thread_subject || k.title} current={current}
      onClose={() => setAdd(false)} onDone={reload} onCreate={() => {}} />}
  </>
}
