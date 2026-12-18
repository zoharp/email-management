import React, { useEffect, useState } from 'react'
import Star from '../Star.jsx'
import { TopicTags } from '../TopicTag.jsx'
import { api, post, put, patch, fmtAgo, syncBody } from '../lib.js'
import { go, Hint, Loading, Prio } from '../App.jsx'
import { ChargeTag } from '../ChargeTag.jsx'
import { KIND, when } from './ComingUp.jsx'
import { HomeCharts, HomeScores } from './HomeCharts.jsx'
import { saveTask } from '../taskDone.js'
import HomeMomentum from './HomeMomentum.jsx'

// Home, the first page: critical tasks, reminders and important emails for today or this week (home.py).
// App state only: Today / This week / Remove never change Gmail.
const VIEWS = [['today', 'Today'], ['week', 'This week']]
const stored = () => { try { return localStorage.getItem('om-home-view') === 'week' ? 'week' : 'today' } catch { return 'today' } }
const day = (iso) => { const [y, m, d] = iso.split('-').map(Number); return new Date(y, m - 1, d) }
const fmt = (iso) => day(iso).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })

function Move({ now, onPick, what }) {
  return <span className="row" style={{ gap: 4 }} role="group" aria-label={what}>
    {VIEWS.map(([k, l]) => <button key={k} className={'pill homepill' + (now === k ? ' on' : '')} aria-pressed={now === k} onClick={() => onPick(k)}>{l}</button>)}</span>
}

function Section({ id, title, n, link, to, empty, children }) {
  return <section id={id} className="card stack" style={{ gap: 0 }}>
    <div className="between" style={{ alignItems: 'center' }}><h2 className="h2">{title} <span className="meta">· {n}</span></h2>
      <button className="lnk" onClick={() => go(to)}>{link}</button></div>
    {n ? children : <div className="meta" style={{ padding: '8px 0' }}>{empty}</div>}
  </section>
}

export default function Home() {
  const [d, setD] = useState(null); const [err, setErr] = useState(null); const [msg, setMsg] = useState('')
  const [view, setViewRaw] = useState(stored); const [undo, setUndo] = useState(null)
  const setView = (v) => { try { localStorage.setItem('om-home-view', v) } catch {} setViewRaw(v) }
  const [st, setSt] = useState(null); const [stErr, setStErr] = useState(null)
  const loadStats = () => api('/home/stats').then((x) => { setSt(x); setStErr(null) }).catch(setStErr)
  const load = () => { loadStats(); return api('/home').then((x) => { setD(x); setErr(null) }).catch(setErr) }
  // A read that meets a running Gmail update can fail now and then (shared connection, R109): one quiet retry
  const loadSafe = () => api('/home').then((x) => { setD(x); setErr(null) })
    .catch(() => new Promise((ok) => setTimeout(ok, 2000)).then(() => load()))
  // Decisions made in Gmail (archived, Trash, 0. Handled) count here too: after the first read a quick update from Gmail,
  // then the lists are read again so those emails drop off (R223, as Review R148)
  useEffect(() => {
    loadStats()
    loadSafe().finally(() => post('/sync', syncBody({ quiet: true })).then((x) => { if (!x.skipped) window.dispatchEvent(new Event('om-sync')) }).catch(() => {}))
    const f = () => { loadSafe() }
    window.addEventListener('om-synced', f); return () => window.removeEventListener('om-synced', f)
  }, [])
  if (!d) return <Loading err={err} />
  const inView = (xs, v = view) => xs.filter((x) => v === 'week' || x.bucket === 'today')
  const count = (v) => inView(d.tasks, v).length + inView(d.reminders, v).length + inView(d.emails, v).length
  // back = how to take the step back, offered as Undo
  const act = (text, p, back) => { setMsg(''); p.then(async () => { await load(); setUndo({ text, back }) }).catch((e) => setMsg(e.message)) }
  const plan = (e, w) => put('/home/plan/' + e.gmail_thread_id, { when: w })
  const planBack = (e) => () => plan(e, e.planned ? (e.do_date <= d.today ? 'today' : 'week') : 'auto')
  const setTask = (k, body, text) => act(text, patch('/tasks/' + k.id, body), () => patch('/tasks/' + k.id, Object.fromEntries(Object.keys(body).map((f) => [f, k[f]]))))
  const tasks = inView(d.tasks); const rems = inView(d.reminders); const emails = inView(d.emails)
  return <div className="stack">
    <div className="between" style={{ alignItems: 'center' }}>
      <div><h1 className="h1">Home <Hint id="home">What needs you now. Move a task or an email to <b>Today</b> or <b>This week</b>; <b>Remove</b> takes an email off Home until a newer one arrives. Nothing changes in Gmail.</Hint></h1><div className="meta">{view === 'today' ? fmt(d.today) : `${fmt(d.today)} – ${fmt(d.week_end)}`}</div></div>
      <div className="pills" role="group" aria-label="Show">{VIEWS.map(([k, l]) => <button key={k} className={'pill' + (view === k ? ' on' : '')} aria-pressed={view === k} onClick={() => setView(k)}>{l} · {count(k)}</button>)}</div>
    </div>
    {msg && <div className="err">{msg}</div>}
    {undo && <div className="ok">{undo.text} <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => { const b = undo.back; b().then(load).then(() => setUndo(null)).catch((e) => setMsg(e.message)) }}>Undo</button></div>}

    <HomeScores d={d} st={st} view={view} tasks={tasks} rems={rems} emails={emails} />
    {stErr && <div className="err">The charts did not load: {stErr.message}</div>}
    <HomeCharts d={d} st={st} />
    <HomeMomentum />

    <Section id="home-tasks" title="Critical tasks" n={tasks.length} link={d.later_critical ? `All tasks (${d.later_critical} critical later)` : 'All tasks'} to="/tasks" empty="No critical task, nothing due.">
      {tasks.map((k) => {
        const late = k.due_date && k.due_date < d.today
        return <div key={k.id} className="item homerow">
          <div className="homemain"><div className="with-tags"><div className="wt-main"><Prio p={k.priority} knot={k.title} /> <button className="subj" onClick={() => go('/tasks/' + k.id)}>{k.title}</button></div>{k.gmail_thread_id && <span className="wt-side"><TopicTags id={k.gmail_thread_id} /></span>}</div>
            <div className="meta">{[k.status === 'Waiting' && 'Waiting' + (k.waiting_on ? ' on ' + k.waiting_on : ''), k.owner, k.org].filter(Boolean).map((x) => x + ' · ')}
              <span style={late ? { color: '#b3261e', fontWeight: 600 } : {}}>{k.due_date ? (late ? 'Overdue · ' : 'Due ') + fmt(k.due_date) : 'No date'}</span>
              {k.gmail_thread_id && <> · <button className="lnk tight" onClick={() => go('/thread/' + k.gmail_thread_id)}><Star id={k.gmail_thread_id} />Open email</button></>}</div></div>
          <div className="homeact"><Move now={k.due_date ? (late ? null : k.bucket) : null} what="Set the due date" onPick={(w) => setTask(k, { due_date: w === 'today' ? d.today : d.week_end }, `Due ${w === 'today' ? 'today' : fmt(d.week_end)}.`)} />
            <button className="lnk" onClick={() => act(k.move_handled ? 'Task done. Email moving to Handled.' : 'Task done.', saveTask(patch, k, k.gmail_thread_id, 'status', 'Done'), () => patch('/tasks/' + k.id, { status: k.status }))}>Done</button></div>
        </div>
      })}
    </Section>

    <Section id="home-reminders" title="Reminders" n={rems.length} link="Coming up" to="/tasks/coming" empty="No reminders.">
      {rems.map((r) => <div key={r.id} className="item homerow">
        <div className="homemain"><div className="with-tags"><div className="wt-main"><span aria-hidden="true">{(KIND[r.kind] || KIND.other)[0]}</span>{' '}
          {r.gmail_thread_id ? <button className="subj" onClick={() => go('/thread/' + r.gmail_thread_id)}><Star id={r.gmail_thread_id} />{r.title}</button> : <b>{r.title}</b>}
          {r.charge && <span style={{ marginLeft: 8 }}><ChargeTag c={r.charge} /></span>}</div>{r.gmail_thread_id && <span className="wt-side"><TopicTags id={r.gmail_thread_id} /></span>}</div>
          <div className="meta"><b>{r.start_date <= d.today ? (r.end_date && r.end_date > d.today ? 'Now' : 'Today') : fmt(r.start_date)}</b> · {when(r)}{r.sender ? ' · ' + r.sender.name : ''}</div></div>
        <div className="homeact">
          {!r.task_id && <button className="lnk" title="Adds a task due on this day" onClick={() => { setMsg(''); setUndo(null); post('/reminders/' + r.id + '/task', {}).then(load).catch((e) => setMsg(e.message)) }}>Make it a task</button>}
          <button className="lnk" onClick={() => act('Reminder done.', patch('/reminders/' + r.id, { status: 'done' }), () => patch('/reminders/' + r.id, { status: 'open' }))}>Done</button>
          <button className="lnk" title="Not a real date: hide it" onClick={() => act('Reminder hidden.', patch('/reminders/' + r.id, { status: 'dismissed' }), () => patch('/reminders/' + r.id, { status: 'open' }))}>Not a reminder</button></div>
      </div>)}
    </Section>

    <Section id="home-emails" title="Important emails" n={emails.length} link="Review" to="/review" empty="No important email waiting for you.">
      {emails.map((e) => <div key={e.gmail_thread_id} className="item homerow">
        <div className="homemain"><div className="with-tags"><div className="wt-main"><Prio p={e.priority} knot={e.topic || e.subject} /> <button className="subj" onClick={() => go('/thread/' + e.gmail_thread_id)}><Star id={e.gmail_thread_id} toggle />{e.topic || e.subject || '(no subject)'}</button>
          {e.vip && <span className="tag warn" style={{ marginLeft: 6 }}>VIP</span>}{e.planned && <span className="tag" style={{ marginLeft: 6 }}>planned by you</span>}</div><span className="wt-side"><TopicTags id={e.gmail_thread_id} /></span></div>
          {e.gist && <div className="rv-gist">{e.gist}</div>}
          <div className="meta">{e.from || e.from_email}{e.org ? ' · ' + e.org : ''} · <span className={fmtAgo(e.date_ms) === 'today' ? 'agoToday' : undefined}>{fmtAgo(e.date_ms)}</span></div></div>
        <div className="homeact"><Move now={e.bucket} what="Handle it" onPick={(w) => act(w === 'today' ? 'Moved to Today.' : 'Moved to This week.', plan(e, w), planBack(e))} />
          <button className="lnk" title="Off Home until a newer email arrives. Gmail does not change." onClick={() => act('Removed from Home.', plan(e, 'remove'), planBack(e))}>Remove</button></div>
      </div>)}
    </Section>
  </div>
}

// Review card + conversation page: put this conversation on Home. Clicking the chosen one again takes the mark away.
export function PlanOnHome({ gid }) {
  const [p, setP] = useState(null); const [err, setErr] = useState('')
  const path = '/home/plan/' + encodeURIComponent(gid)
  useEffect(() => { api(path).then((x) => setP(x.plan)).catch(() => {}) }, [gid])
  return <span className="row" style={{ gap: 6 }}><span className="meta">Show on Home:</span>
    <Move now={p} what="Show on Home" onPick={(w) => put(path, { when: p === w ? 'auto' : w }).then((x) => { setP(x.plan); setErr('') }).catch((e) => setErr(e.message))} />
    {err && <span className="err">{err}</span>}</span>
}
