import React, { useEffect, useState } from 'react'
import Star from '../Star.jsx'
import { api, post, patch, fmtDate, gmailLink, md } from '../lib.js'
import { CardFields } from './Card.jsx'
import { useNav, useTitle } from '../nav.jsx'
import { go, Hint, Loading, Prio } from '../App.jsx'
import { PlanOnHome } from './Home.jsx'
import { AddToTopic } from './Topics.jsx'
import { Labels } from './Insights.jsx'
import { TeachButton } from './Teach.jsx'
import { Brief } from './Brief.jsx'
import { RecipientInput } from '../Mention.jsx'

export default function Thread({ param, status }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const [draft, setDraft] = useNav('draft', ''); const [replyAll, setReplyAll] = useNav('all', false)
  const [addTo, setAddTo] = useNav('to', []); const [addCc, setAddCc] = useNav('cc', [])
  const [preview, setPreview] = useState(null); const [msg, setMsg] = useState(null); const [addTopic, setAddTopic] = useState(false)
  const [ask, setAsk] = useNav('ask', ''); const [writing, setWriting] = useState(false); const [engine, setEngine] = useState(null); const [out, setOut] = useState(null); const [busy, setBusy] = useState(false); const [saved, setSaved] = useState(false)
  const reload = () => api('/threads/' + encodeURIComponent(param)).then(setD)
  useEffect(() => {
    setD(null); api('/threads/' + encodeURIComponent(param)).then((x) => {
      setD(x)
      const lastIn = [...x.messages].reverse().find((m) => m.direction === 'in')
      setDraft((x0) => x0 || `Hi ${(lastIn?.from_name || '').split(' ')[0]},\n\n\n\nBest,\nZohar`)   // Back keeps what you wrote
    }).catch(setErr)
  }, [param])
  useTitle(d && (d.thread.subject || '(no subject)'))
  if (!d) return <Loading err={err} />
  const t = d.thread
  const lastIn = [...d.messages].reverse().find((m) => m.direction === 'in')
  const me = (status?.email || '').toLowerCase()
  const arr = (x) => { try { return Array.isArray(x) ? x : JSON.parse(x || '[]') } catch { return [] } }
  const baseTo = lastIn ? [lastIn.from_email.toLowerCase()] : []
  const baseCc = replyAll && lastIn ? [...new Set([...arr(lastIn.to_emails), ...arr(lastIn.cc_emails)].map((e) => e.toLowerCase()))]
    .filter((e) => e !== me && !baseTo.includes(e)) : []

  async function writeIt() {
    setWriting(true); setMsg(null); setSaved(false)
    try {
      const r = await post('/drafts/write', { gmail_thread_id: t.gmail_thread_id, instruction: ask, reply_all: replyAll, extra_to: addTo, extra_cc: addCc })
      setDraft(r.body); setEngine(r.engine)
    } catch (e) { setMsg({ error: e.message }) } finally { setWriting(false) }
  }
  async function makeDraft() {
    setMsg(null)
    try {
      setPreview(await post('/actions/preview', { items: [{ gmail_thread_id: t.gmail_thread_id, action: 'reply', eligible_message_id: lastIn.gmail_message_id, draft_body: draft, reply_all: replyAll, extra_to: addTo, extra_cc: addCc }] }))
    } catch (e) { setMsg({ error: e.message }) }
  }
  async function run() {
    try { const r = await post('/actions/execute', { batch_id: preview.batch_id, confirm_token: preview.confirm_token }); setPreview(null); const done = r.items[0].result === 'done'; setSaved(done); setMsg(done ? { ok: 'Draft saved in Gmail. Open Gmail to read and send it.' } : { error: r.items[0].result_detail }) }
    catch (e) { setPreview(null); setMsg({ error: e.message }) }
  }

  // Send (D69): the box shows what the server stored, and exactly that goes out
  async function askSend() {
    setMsg(null); setBusy(true)
    try { setOut(await post('/send/preview', { gmail_thread_id: t.gmail_thread_id, parent_id: lastIn.gmail_message_id, body: draft, reply_all: replyAll, extra_to: addTo, extra_cc: addCc })) }
    catch (e) { setMsg({ error: e.message }) } finally { setBusy(false) }
  }
  async function sendNow() {
    setBusy(true)
    try {
      const r = await post('/send/approve', { id: out.id, confirm_token: out.confirm_token })
      if (r.status === 'sent') { setDraft(''); setAsk(''); setAddTo([]); setAddCc([]); setSaved(false); setMsg({ ok: 'Sent to ' + [...r.to, ...r.cc].join(', ') + '.' }); reload().catch(() => {}) }
      else setMsg({ error: r.detail })
    } catch (e) { setMsg({ error: e.status && e.status < 500 ? e.message : 'No answer from the app, so the email may or may not have been sent. Look in Gmail Sent before you send it again.' }) }
    finally { setOut(null); setBusy(false) }
  }

  return <div className="stack">
    <div><h1 className="h1"><Star id={t.gmail_thread_id} />{t.subject}</h1>
      <div className="meta">{t.org || '—'} · {d.messages.length} messages · <a href={gmailLink(status?.email, t.gmail_thread_id)} target="_blank" rel="noopener">Open in Gmail</a> · <TeachButton subject={t.subject} gmailThreadId={t.gmail_thread_id} onSaved={reload} className="lnk" /></div>
      <div className="row" style={{ marginTop: 6, flexWrap: 'wrap' }}><Labels labels={d.labels} />
        {(d.topics || []).map((x) => <button key={x.key} className="tag" style={{ border: 0, cursor: 'pointer' }} onClick={() => go('/topic/' + x.key)}>Topic: {x.title}</button>)}
        <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => setAddTopic(true)}>Add to topic</button></div>
      <PlanOnHome gid={t.gmail_thread_id} key={'plan' + t.gmail_thread_id} />
      {(d.notes || []).map((n) => <div key={n.kind} className="note">{n.note}<span className="meta"> · your comment on {n.kind}{n.status === 'removed' ? ' (removed)' : ''}</span></div>)}</div>
    <Hint id="thread">Tell the AI what to answer and it writes the reply, following the <b>Cards</b> of the people and company you write to. <b>Save as Gmail draft</b> creates an unsent draft; you send it from Gmail. <b>Send…</b> shows the email and who gets it, and sends it only when you approve.</Hint>
    <div className="cols">
      <div className="wide stack">
        <Brief gid={t.gmail_thread_id} key={t.gmail_thread_id} />
        <Messages d={d} t={t} reload={reload} />
        {lastIn && <div className="card stack">
          <div className="between" style={{ alignItems: 'center' }}><p className="cap">Reply as a draft</p>
            <div className="row" style={{ fontSize: 13 }}>
              <label className="row" style={{ gap: 4 }}><input type="radio" checked={!replyAll} onChange={() => setReplyAll(false)} /> Reply</label>
              <label className="row" style={{ gap: 4 }}><input type="radio" checked={replyAll} onChange={() => setReplyAll(true)} /> Reply all</label></div></div>
          <div className="meta">To: {lastIn.from_name} &lt;{lastIn.from_email}&gt;{baseCc.length ? ' · Cc: ' + baseCc.join(', ') : ''}. Threaded under the latest message.</div>
          <div className="recip-row"><label className="lbl" htmlFor="add-to">Add To</label>
            <RecipientInput id="add-to" value={addTo} onChange={setAddTo} exclude={[...baseTo, ...addCc]} placeholder="Name, email or @…" /></div>
          <div className="recip-row"><label className="lbl" htmlFor="add-cc">Add Cc</label>
            <RecipientInput id="add-cc" value={addCc} onChange={setAddCc} exclude={[...baseTo, ...baseCc, ...addTo]} placeholder="Name, email or @…" /></div>
          <label className="lbl" htmlFor="ask">What should the reply say?</label>
          <textarea id="ask" className="ta" rows={2} value={ask} onChange={(e) => setAsk(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && ask.trim()) writeIt() }}
            placeholder="e.g. Yes, Tuesday 10am works. Send the updated quote by Friday." />
          <div className="row"><button className="btn" onClick={writeIt} disabled={writing || !ask.trim()}>{writing ? 'Writing…' : 'Write the draft'}</button>
            {engine === 'template' && <span className="meta">No AI key set: a plain template. Edit it below.</span>}</div>
          <label className="lbl" htmlFor="draft">Draft (edit before saving)</label>
          <textarea id="draft" className="ta" rows={10} value={draft} onChange={(e) => { setDraft(e.target.value); setSaved(false) }} />
          {status?.mode === 'live' && !status?.gmail_can_draft && <div className="meta">Drafts are not allowed yet. <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/settings')}>Settings → Allow drafts</button></div>}
          {status?.mode === 'live' && !status?.gmail_can_send && <div className="meta">Sending from here is off. <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/settings')}>Settings → Allow sending</button></div>}
          {msg?.ok && <div className="ok">{msg.ok}</div>}{msg?.error && <div className="err">{msg.error}</div>}
          {saved && <div><TeachButton subject={t.subject} gmailThreadId={t.gmail_thread_id} onSaved={reload} className="btn2" kind="writing"
            label="Teach the AI from this reply" /></div>}
          <div className="row"><button className="btn" onClick={makeDraft} disabled={!draft.trim()}>Save as Gmail draft</button>
            {status?.gmail_can_send && <button className="btn2" onClick={askSend} disabled={busy || !draft.trim()}>Send…</button>}
            <button className="btn2" onClick={() => post('/tasks', { title: 'Follow up: ' + t.subject, gmail_thread_id: t.gmail_thread_id }).then(() => { setMsg({ ok: 'Task created.' }); reload() })}>Mark as task</button></div>
          {d.tone && <details><summary className="meta" style={{ cursor: 'pointer' }}>Your tone and style (Playbook)</summary><div className="md" dangerouslySetInnerHTML={{ __html: md(d.tone) }} /></details>}
        </div>}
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
    {out && <div className="overlay" role="dialog" aria-modal="true" aria-label="Send this email?"><div className="modal">
      <h2 className="h2">Send this email?</h2>
      <div style={{ overflowWrap: 'anywhere' }}>
        <div className="txt"><b>From:</b> {out.from}</div>
        <div className="txt" id="send-to"><b>To ({out.to.length}):</b> {out.to.join(', ')}</div>
        {out.cc.length > 0 && <div className="txt" id="send-cc"><b>Cc ({out.cc.length}):</b> {out.cc.join(', ')}</div>}
        <div className="txt"><b>Subject:</b> {out.subject}</div></div>
      {out.goes_elsewhere && <div className="warnbox">{out.sender} asked for replies at another address: {out.to[0]}. Check that this is right.</div>}
      {out.has_draft && <div className="warnbox">This conversation also has a draft in Gmail. It stays there; delete it in Gmail if you no longer need it.</div>}
      <div className="body" id="send-body" style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{out.body}</div>
      <div className="meta">It goes out as soon as you click Send now, and it can’t be taken back.</div>
      <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn2" disabled={busy} onClick={() => setOut(null)}>Back</button><button className="btn" disabled={busy} onClick={sendNow}>{busy ? 'Sending…' : 'Send now'}</button></div>
    </div></div>}
    {preview && <div className="overlay" role="dialog" aria-modal="true"><div className="modal">
      <h2 className="h2">Save this draft in Gmail?</h2>
      <div className="meta" style={{ wordBreak: 'break-all' }}>{preview.items[0].description}</div>
      <div className="body">{draft}</div>
      <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn2" onClick={() => setPreview(null)}>Back</button><button className="btn" onClick={run}>Save draft</button></div>
    </div></div>}
  </div>
}

// The emails of the conversation, newest first. Each can be folded to one line; Back keeps what you folded.
function Messages({ d, t, reload }) {
  const [folded, setFolded] = useNav('folded', {})
  const list = [...d.messages].reverse()
  const allFolded = list.every((m) => folded[m.gmail_message_id])
  const toggle = (id) => setFolded((x) => ({ ...x, [id]: !x[id] }))
  return <div className="card" id="thread-messages">
    <div className="between" style={{ alignItems: 'center' }}><p className="cap">Conversation · newest first</p>
      {list.length > 1 && <button className="lnk" onClick={() => setFolded(allFolded ? {} : Object.fromEntries(list.map((m) => [m.gmail_message_id, true])))}>{allFolded ? 'Unfold all' : 'Fold all'}</button>}</div>
    {list.map((m) => {
      const id = m.gmail_message_id; const shut = !!folded[id]; const text = m.body_text || m.snippet || ''
      return <div key={id} className="item" style={{ flexDirection: 'column', gap: 4 }}>
        <div className="between" style={{ alignItems: 'center', width: '100%' }}>
          <button className="msgfold" aria-expanded={!shut} title={shut ? 'Unfold this email' : 'Fold this email'} onClick={() => toggle(id)}>
            <span className="msgarrow" aria-hidden="true">{shut ? '▸' : '▾'}</span>
            <b>{m.direction === 'out' ? 'You' : m.from_name || m.from_email}</b>{m.importance === 'vip' && <span className="tag warn">VIP</span>}
            {shut && <span className="msgsnip">{text.slice(0, 200).replace(/\s+/g, ' ')}</span>}</button>
          <span className="meta">{fmtDate(m.internal_ms, true)}{m.label_names?.length ? ' · ' + m.label_names.join(', ') : ''} · <TeachButton
            subject={t.subject} gmailThreadId={t.gmail_thread_id} onSaved={reload} className="lnk" kind={m.direction === 'out' ? 'writing' : 'term'}
            label={m.direction === 'out' ? 'Teach from what I wrote' : 'Teach'} /></span></div>
        {!shut && m.person_notes && <div className="meta">How to work with them: {m.person_notes}</div>}
        {!shut && <div className="txt" style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>{text}</div>}
      </div>
    })}
  </div>
}

const isOpen = (k) => k.status === 'Open' || k.status === 'Waiting'

// Side panel: the topics of this conversation (open, take out, add to another)
function ThreadTopics({ d, reload, onAdd }) {
  const [err, setErr] = useState(null); const [busy, setBusy] = useState(false)
  const list = d.topics || []
  async function takeOut(x) {
    setBusy(true); setErr(null)
    try { await post(`/topics/${x.key}/threads`, { gmail_thread_id: d.thread.gmail_thread_id, remove: true }); await reload() }
    catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  return <div className="card stack" style={{ gap: 8 }} id="thread-topics">
    <div className="between" style={{ alignItems: 'baseline' }}><p className="cap">Topics</p><button className="lnk" onClick={onAdd}>Add to topic</button></div>
    {list.map((x) => <div key={x.key} className="item">
      <span style={{ minWidth: 0, overflowWrap: 'anywhere' }}><button className="lnk" style={{ padding: 0, minHeight: 0, textAlign: 'left', whiteSpace: 'normal' }} onClick={() => go('/topic/' + x.key)}>{x.title}</button>
        {x.category && <span className="tag" style={{ marginLeft: 6 }}>{x.category}</span>}</span>
      <button className="lnk" style={{ padding: 0, minHeight: 0, flexShrink: 0 }} disabled={busy} aria-label={'Take out of ' + x.title} onClick={() => takeOut(x)}>Take out</button></div>)}
    {!list.length && <div className="meta">Not in a topic yet.</div>}
    {err && <div className="err">{err}</div>}
  </div>
}

// Side panel: tasks of this conversation (add, tick, status, due), then other open tasks of the same company
function ThreadTasks({ d, today, reload }) {
  const [title, setTitle] = useState(''); const [err, setErr] = useState(null); const [busy, setBusy] = useState(false)
  const run = (p) => { setErr(null); return p.then(reload).catch((e) => setErr(e.message)) }
  const set = (k, field, v) => run(patch('/tasks/' + k.id, { [field]: v }))
  const mine = [...d.tasks].sort((a, b) => isOpen(b) - isOpen(a))
  const other = (d.org?.tasks || []).filter((k) => isOpen(k) && k.thread_id !== d.thread.id)
  async function add(e) {
    e.preventDefault()
    if (!title.trim() || busy) return
    setBusy(true)
    await run(post('/tasks', { title: title.trim(), gmail_thread_id: d.thread.gmail_thread_id }).then((r) => { if (!r.created) throw new Error('This conversation already has a task with that name.'); setTitle('') }))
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
        <input className="inp" style={{ width: 150 }} type="date" value={k.due_date || ''} onChange={(e) => set(k, 'due_date', e.target.value)} aria-label="Task due date" /></div>}
      {isOpen(k) && k.due_date && k.due_date < today && <div className="meta" style={{ color: '#b3261e', fontWeight: 600 }}>Overdue</div>}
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
