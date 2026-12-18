import React, { useEffect, useState } from 'react'
import Recipients from '../Recipients.jsx'
import Star from '../Star.jsx'
import TaskNote from '../TaskNote.jsx'
import { api, post, patch, fmtDate, gmailLink, md } from '../lib.js'
import { CardFields } from './Card.jsx'
import { useNav, useTitle } from '../nav.jsx'
import { go, Hint, Loading, Prio } from '../App.jsx'
import { PlanOnHome } from './Home.jsx'
import { AddToTopic } from './Topics.jsx'
import { useTopicAdded, useTopicJobs } from '../topicJobs.js'
import { Labels } from './Insights.jsx'
import { TeachButton } from './Teach.jsx'
import { Brief } from './Brief.jsx'
import { ThreadNote } from '../NoteTag.jsx'
import { ReplyBox } from './Reply.jsx'
import { EmailBody, EmailView, PlainText } from '../EmailBody.jsx'
import { Attachments } from '../Attachments.jsx'
import { RoleTag } from '../RoleTag.jsx'
import { saveTask } from '../taskDone.js'

export default function Thread({ param, status }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const [addTopic, setAddTopic] = useState(false); const [fwd, setFwd] = useState(null)
  const reload = () => api('/threads/' + encodeURIComponent(param)).then(setD)
  useEffect(() => {
    setD(null); reload().catch(setErr)
  }, [param])
  useTopicAdded(param, reload)
  useTitle(d && (d.thread.subject || '(no subject)'))
  if (!d) return <Loading err={err} />
  const t = d.thread
  return <div className="stack">
    <div><h1 className="h1"><Star id={t.gmail_thread_id} toggle />{t.subject} <Hint id="thread">Write the reply yourself, or click <b>Write with AI</b>: it follows the <b>Cards</b> of the people and company you write to. <b>Save as Gmail draft</b> keeps it unsent in Gmail. <b>Send…</b> shows the email and who gets it, and sends it only when you approve; tick <b>Move to Handled</b> there to close the conversation too. <b>Forward</b> works the same way. <b>Formatted</b>, above the emails, shows links and pictures.</Hint></h1>
      <div className="meta">{t.org || '—'} · {d.messages.length} messages · <a href={gmailLink(status?.email, t.gmail_thread_id)} target="_blank" rel="noopener">Open in Gmail</a> · <TeachButton subject={t.subject} gmailThreadId={t.gmail_thread_id} onSaved={reload} className="lnk" /></div>
      <div className="row" style={{ marginTop: 6, flexWrap: 'wrap' }}><Labels labels={d.labels} />
        {(d.topics || []).map((x) => <button key={x.key} className="tag" style={{ border: 0, cursor: 'pointer' }} onClick={() => go('/topic/' + x.key)}>{x.icon ? x.icon + ' ' : 'Topic: '}{x.title}</button>)}
        <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => setAddTopic(true)}>Add to topic</button></div>
      <PlanOnHome gid={t.gmail_thread_id} key={'plan' + t.gmail_thread_id} />
      <div style={{ marginTop: 6 }}><ThreadNote id={t.gmail_thread_id} always key={'note' + t.gmail_thread_id} /></div>
      {(d.notes || []).map((n) => <div key={n.kind} className="note">{n.note}<span className="meta"> · your comment on {n.kind}{n.status === 'removed' ? ' (removed)' : ''}</span></div>)}</div>
    <div className="cols">
      <div className="wide stack">
        <Brief gid={t.gmail_thread_id} key={t.gmail_thread_id} />
        <ReplyBox d={d} status={status} reload={reload} forward={fwd} key={'reply' + t.gmail_thread_id}>{(say) =>
          <button className="btn2" onClick={() => post('/tasks', { title: 'Follow up: ' + t.subject, gmail_thread_id: t.gmail_thread_id }).then((r) => { say({ ok: r.updated ? 'Added to the open task of this conversation.' : 'Task created.' }); reload() })}>Mark as task</button>}</ReplyBox>
        <Messages d={d} t={t} reload={reload} onForward={(id) => setFwd({ id })} />
      </div>
      <div className="narrow stack">
        <ThreadTasks d={d} today={status?.today} reload={reload} />
        <ThreadTopics d={d} reload={reload} onAdd={() => setAddTopic(true)} />
        {(d.cards || []).length > 0 && <div className="card stack" style={{ gap: 8 }}>
          <p className="cap">Cards</p>
          <div className="meta">The AI follows these when it writes the reply.</div>
          {d.cards.map((c, i) => <details key={c.id} open={i === 0} className="item" style={{ flexDirection: 'column', alignItems: 'stretch' }}>
            <summary style={{ cursor: 'pointer' }}><b style={{ fontWeight: 600 }}>{c.name}</b>{c.importance === 'vip' && <span className="tag warn" style={{ marginLeft: 6 }}>VIP</span>}
              {!(c.notes || c.instructions) && <span className="meta"> · empty</span>}
              <button className="lnk" style={{ padding: 0, minHeight: 0, marginLeft: 8 }} onClick={(e) => { e.preventDefault(); go('/person/' + c.id) }}>Open</button></summary>
            <div className="meta">{c.role ? c.role + ' · ' : ''}{c.email}</div>
            <CardFields id={'tc' + c.id} item={c} rows={2} onSave={(b) => patch('/people/' + c.id, b).then(reload)} />
          </details>)}
        </div>}
        {d.org ? <div className="card">
          <div className="between" style={{ alignItems: 'baseline' }}><p className="cap">Account</p><button className="lnk" onClick={() => go('/org/' + d.org.id)}>Open</button></div>
          <div style={{ fontWeight: 600, marginTop: 4 }}>{d.org.name}</div>
          <div className="meta">{d.org.kind}{d.org.since ? ' since ' + d.org.since : ''} · {d.org.threads} conversations{d.org.owner ? ' · owner ' + d.org.owner : ''}</div>
          <details style={{ marginTop: 6 }} open={!!(d.org.notes || d.org.instructions)}><summary className="meta" style={{ cursor: 'pointer' }}>Company card{!(d.org.notes || d.org.instructions) ? ' · empty' : ''}</summary>
            <CardFields id={'to' + d.org.id} item={d.org} rows={2} company onSave={(b) => patch('/orgs/' + d.org.id, b).then(reload)} /></details>
          <p className="cap" style={{ marginTop: 12 }}>People</p>
          {d.org.people.slice(0, 6).map((p) => <div key={p.id} className="item"><span><b style={{ fontWeight: 600 }}>{p.name}</b>{p.importance === 'vip' && <span className="tag warn" style={{ marginLeft: 6 }}>VIP</span>}<br /><span className="meta">{p.role || p.email}</span></span><span className="meta">{fmtDate(p.last_ms)}</span></div>)}
          <p className="cap" style={{ marginTop: 12 }}>Recent conversations</p>
          {(d.org.years[0]?.items || []).slice(0, 5).map((x) => <div key={x.gmail_thread_id} className="item"><button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/thread/' + x.gmail_thread_id)}><Star id={x.gmail_thread_id} />{x.subject}</button><span className="meta">{fmtDate(x.latest_ms)}</span></div>)}
        </div> : <div className="card meta">No organization matched for this conversation.</div>}
        {d.taught?.length > 0 && <div className="card"><p className="cap">What you taught the AI</p>
          {d.taught.map((k) => <details key={k.key} className="item" style={{ flexDirection: 'column' }}><summary style={{ cursor: 'pointer', fontWeight: 600 }}>{k.term}</summary>
            <div className="md" dangerouslySetInnerHTML={{ __html: md(k.body_md) }} /></details>)}
          <button className="lnk" style={{ padding: 0 }} onClick={() => go('/playbook?tab=taught')}>All you taught</button></div>}
      </div>
    </div>
    {addTopic && <AddToTopic thread={t.gmail_thread_id} subject={t.subject} current={(d.topics || []).map((x) => x.key)} onClose={() => setAddTopic(false)} onDone={reload} />}
  </div>
}

// The emails of the conversation, newest first. Each can be folded to one line; Back keeps what you folded.
function Messages({ d, t, reload, onForward }) {
  const [folded, setFolded] = useNav('folded', {})
  const list = [...d.messages].reverse()
  const allFolded = list.every((m) => folded[m.gmail_message_id])
  const toggle = (id) => setFolded((x) => ({ ...x, [id]: !x[id] }))
  return <div className="card" id="thread-messages">
    <div className="between" style={{ alignItems: 'center' }}><p className="cap">Conversation · newest first</p>
      <EmailView />
      {list.length > 1 && <button className="lnk" onClick={() => setFolded(allFolded ? {} : Object.fromEntries(list.map((m) => [m.gmail_message_id, true])))}>{allFolded ? 'Unfold all' : 'Fold all'}</button>}</div>
    {list.map((m) => {
      const id = m.gmail_message_id; const shut = !!folded[id]; const text = m.body_text || m.snippet || ''
      return <div key={id} className="item" style={{ flexDirection: 'column', gap: 4 }}>
        <div className="between" style={{ alignItems: 'center', width: '100%' }}>
          <button className="msgfold" aria-expanded={!shut} title={shut ? 'Unfold this email' : 'Fold this email'} onClick={() => toggle(id)}>
            <span className="msgarrow" aria-hidden="true">{shut ? '▸' : '▾'}</span>
            <b>{m.direction === 'out' ? 'You' : m.from_name || m.from_email}</b><RoleTag role={m.my_role} />{m.importance === 'vip' && <span className="tag warn">VIP</span>}
            {m.attachments?.length > 0 && <span className="meta" title={m.attachments.map((f) => f.name).join(', ')}>📎 {m.attachments.length}</span>}
            {shut && <span className="msgsnip">{text.slice(0, 200).replace(/\s+/g, ' ')}</span>}</button>
          <span className="meta">{fmtDate(m.internal_ms, true)}{m.label_names?.length ? ' · ' + m.label_names.join(', ') : ''} · <button className="lnk" onClick={() => onForward(id)}>Forward</button> · <TeachButton
            subject={t.subject} gmailThreadId={t.gmail_thread_id} onSaved={reload} className="lnk" kind={m.direction === 'out' ? 'writing' : 'term'}
            label={m.direction === 'out' ? 'Teach from what I wrote' : 'Teach'} /></span></div>
        {!shut && (m.from_name || m.from_email) && <div className="meta" style={{ overflowWrap: 'anywhere' }}>From: {m.from_name || ''}{m.from_email ? (m.from_name ? ' <' + m.from_email + '>' : m.from_email) : ''}</div>}
        {!shut && <Recipients r={m.rcpt} />}
        {!shut && m.person_notes &&<div className="meta">How to work with them: {m.person_notes}</div>}
        {!shut && <EmailBody id={id}><div className="txt" style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}><PlainText text={text} /></div></EmailBody>}
        {!shut && <Attachments id={id} list={m.attachments} />}
      </div>
    })}
  </div>
}

const isOpen = (k) => k.status === 'Open' || k.status === 'Waiting'

// Side panel: the topics of this conversation (open, take out, add to another)
function ThreadTopics({ d, reload, onAdd }) {
  const [err, setErr] = useState(null); const [busy, setBusy] = useState(false)
  const list = d.topics || []
  const saving = useTopicJobs().filter((j) => j.state === 'saving' && j.form.thread === d.thread.gmail_thread_id)
  async function takeOut(x) {
    setBusy(true); setErr(null)
    try { await post(`/topics/${x.key}/threads`, { gmail_thread_id: d.thread.gmail_thread_id, remove: true }); await reload() }
    catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  return <div className="card stack" style={{ gap: 8 }} id="thread-topics">
    <div className="between" style={{ alignItems: 'baseline' }}><p className="cap">Topics</p><button className="lnk" onClick={onAdd}>Add to topic</button></div>
    {list.map((x) => <div key={x.key} className="item">
      <span style={{ minWidth: 0, overflowWrap: 'anywhere' }}><button className="lnk" style={{ padding: 0, minHeight: 0, textAlign: 'left', whiteSpace: 'normal' }} onClick={() => go('/topic/' + x.key)}>{x.icon && <span aria-hidden="true">{x.icon} </span>}{x.title}</button>
        {x.category && <span className="tag" style={{ marginLeft: 6 }}>{x.category}</span>}</span>
      <button className="lnk" style={{ padding: 0, minHeight: 0, flexShrink: 0 }} disabled={busy} aria-label={'Take out of ' + x.title} onClick={() => takeOut(x)}>Take out</button></div>)}
    {saving.map((j) => <div key={j.id} className="item"><span>{j.form.title}</span><span className="meta">Creating…</span></div>)}
    {!list.length && !saving.length && <div className="meta">Not in a topic yet.</div>}
    {err && <div className="err">{err}</div>}
  </div>
}

// Side panel: tasks of this conversation (add, tick, status, due), then other open tasks of the same company
function ThreadTasks({ d, today, reload }) {
  const [title, setTitle] = useState(''); const [err, setErr] = useState(null); const [busy, setBusy] = useState(false)
  const run = (p) => { setErr(null); return p.then(reload).catch((e) => { setErr(e.message); reload().catch(() => {}) }) }
  const set = (k, field, v) => run(saveTask(patch, k, d.thread.gmail_thread_id, field, v))
  const mine = [...d.tasks].sort((a, b) => isOpen(b) - isOpen(a))
  const other = (d.org?.tasks || []).filter((k) => isOpen(k) && k.thread_id !== d.thread.id)
  async function add(e) {
    e.preventDefault()
    if (!title.trim() || busy) return
    setBusy(true)
    await run(post('/tasks', { title: title.trim(), gmail_thread_id: d.thread.gmail_thread_id }).then((r) => { if (!r.created && !r.updated) throw new Error('This conversation already has a task with that name.'); setTitle('') }))
    setBusy(false)
  }
  const due = (k) => k.due_date ? (isOpen(k) && k.due_date < today ? 'Overdue · ' : 'Due ') + k.due_date : ''
  return <div className="card stack" style={{ gap: 8 }} id="thread-tasks">
    <div className="between" style={{ alignItems: 'baseline' }}><p className="cap">Tasks</p><button className="lnk" onClick={() => go('/tasks')}>All tasks</button></div>
    {mine.map((k) => <div key={k.id} className="item" style={{ flexDirection: 'column', alignItems: 'stretch', gap: 4 }}>
      <div className="row" style={{ flexWrap: 'nowrap', alignItems: 'flex-start' }}>
        <input type="checkbox" checked={k.status === 'Done'} aria-label={'Done: ' + k.title} onChange={(e) => set(k, 'status', e.target.checked ? 'Done' : 'Open')} />
        <span style={{ minWidth: 0, overflowWrap: 'anywhere', ...(isOpen(k) ? {} : { textDecoration: 'line-through', opacity: 0.65 }) }}><Prio p={k.priority} />{' '}
          <button className="lnk" style={{ padding: 0, minHeight: 0, textAlign: 'left', whiteSpace: 'normal' }} onClick={() => go('/tasks/' + k.id)}>{k.title}</button></span></div>
      {(k.next_action || k.owner || k.waiting_on) && <div className="meta">{[k.next_action && 'Next: ' + k.next_action, k.owner && 'Owner: ' + k.owner, k.waiting_on && 'Waiting on: ' + k.waiting_on].filter(Boolean).join(' · ')}</div>}
      {isOpen(k) && <div className="row">
        <select className="sel" value={k.status} onChange={(e) => set(k, 'status', e.target.value)} aria-label="Task status">{['Open', 'Waiting', 'Done', 'Canceled'].map((x) => <option key={x}>{x}</option>)}</select>
        <input className="inp" style={{ width: 150 }} type="date" value={k.due_date || ''} onChange={(e) => set(k, 'due_date', e.target.value)} aria-label="Task due date" />
        <label className="row meta" style={{ gap: 4 }} title="When you mark this task Done, this email moves to 0. Handled"><input type="checkbox" checked={!!k.move_handled} onChange={(e) => set(k, 'move_handled', e.target.checked)} /> Move to Handled when done</label></div>}
      {isOpen(k) && k.due_date && k.due_date < today && <div className="meta" style={{ color: '#b3261e', fontWeight: 600 }}>Overdue</div>}
      <TaskNote task={k} onSaved={reload} />
    </div>)}
    {!mine.length && <div className="meta">No tasks on this conversation yet.</div>}
    <form className="row" style={{ flexWrap: 'nowrap' }} onSubmit={add}>
      <input className="inp" style={{ flex: '1 1 0', minWidth: 0 }} placeholder="Add a task" aria-label="Add a task" value={title} onChange={(e) => setTitle(e.target.value)} />
      <button className="btn2" disabled={busy || !title.trim()}>Add</button></form>
    {err && <div className="err">{err}</div>}
    {other.length > 0 && <details><summary className="meta" style={{ cursor: 'pointer' }}>Other open tasks · {d.org.display_name || d.org.name} ({other.length})</summary>
      {other.map((k) => <div key={k.id} className="item"><span><Prio p={k.priority} /> <button className="lnk" style={{ padding: 0, minHeight: 0, textAlign: 'left', whiteSpace: 'normal' }} onClick={() => go('/tasks/' + k.id)}>{k.title}</button></span><span className="meta">{due(k)}</span></div>)}
    </details>}
  </div>
}
