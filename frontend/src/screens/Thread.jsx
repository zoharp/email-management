import React, { useEffect, useState } from 'react'
import { api, post, fmtDate, gmailLink, md } from '../lib.js'
import { go, Hint, Loading } from '../App.jsx'

export default function Thread({ param, status }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const [draft, setDraft] = useState(''); const [replyAll, setReplyAll] = useState(false)
  const [preview, setPreview] = useState(null); const [msg, setMsg] = useState(null)
  useEffect(() => {
    setD(null); api('/threads/' + encodeURIComponent(param)).then((x) => {
      setD(x)
      const lastIn = [...x.messages].reverse().find((m) => m.direction === 'in')
      setDraft(`Hi ${(lastIn?.from_name || '').split(' ')[0]},\n\n\n\nBest,\nZohar`)
    }).catch(setErr)
  }, [param])
  if (!d) return <Loading err={err} />
  const t = d.thread
  const lastIn = [...d.messages].reverse().find((m) => m.direction === 'in')

  async function makeDraft() {
    setMsg(null)
    try {
      setPreview(await post('/actions/preview', { items: [{ gmail_thread_id: t.gmail_thread_id, action: 'reply', eligible_message_id: lastIn.gmail_message_id, draft_body: draft, reply_all: replyAll }] }))
    } catch (e) { setMsg({ error: e.message }) }
  }
  async function run() {
    try { const r = await post('/actions/execute', { batch_id: preview.batch_id, confirm_token: preview.confirm_token }); setPreview(null); setMsg({ ok: r.items[0].result === 'done' ? 'Draft saved in Gmail. Open Gmail to read and send it.' : r.items[0].result_detail }) }
    catch (e) { setPreview(null); setMsg({ error: e.message }) }
  }

  return <div className="stack">
    <button className="lnk" onClick={() => history.back()}>← Back</button>
    <div><h1 className="h1">{t.subject}</h1>
      <div className="meta">{t.org || '—'} · {d.messages.length} messages · <a href={gmailLink(status?.email, t.gmail_thread_id)} target="_blank" rel="noopener">Open in Gmail</a></div></div>
    <Hint id="thread">Read the whole conversation with the customer's context on the side. <b>Save as Gmail draft</b> creates an unsent draft. You send it from Gmail.</Hint>
    <div className="cols">
      <div className="wide stack">
        <div className="card"><p className="cap">Conversation</p>
          {d.messages.map((m) => <div key={m.gmail_message_id} className="item" style={{ flexDirection: 'column', gap: 4 }}>
            <div className="between" style={{ alignItems: 'center', width: '100%' }}>
              <b style={{ fontSize: 13 }}>{m.direction === 'out' ? 'You' : m.from_name}{m.importance === 'vip' && <span className="tag warn" style={{ marginLeft: 6 }}>VIP</span>}</b>
              <span className="meta">{fmtDate(m.internal_ms, true)}{(m.labels || '').includes('INBOX') ? ' · in Inbox' : ''}</span></div>
            {m.person_notes && <div className="meta">Note: {m.person_notes}</div>}
            <div className="txt" style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}>{m.body_text || m.snippet}</div>
          </div>)}
        </div>
        {lastIn && <div className="card stack">
          <div className="between" style={{ alignItems: 'center' }}><p className="cap">Reply as a draft</p>
            <div className="row" style={{ fontSize: 13 }}>
              <label className="row" style={{ gap: 4 }}><input type="radio" checked={!replyAll} onChange={() => setReplyAll(false)} /> Reply</label>
              <label className="row" style={{ gap: 4 }}><input type="radio" checked={replyAll} onChange={() => setReplyAll(true)} /> Reply all</label></div></div>
          <div className="meta">To: {lastIn.from_name} &lt;{lastIn.from_email}&gt;. Threaded under the latest message.</div>
          <label className="sr" htmlFor="draft">Draft</label>
          <textarea id="draft" className="ta" rows={8} value={draft} onChange={(e) => setDraft(e.target.value)} />
          {msg?.ok && <div className="ok">{msg.ok}</div>}{msg?.error && <div className="err">{msg.error}</div>}
          <div className="row"><button className="btn" onClick={makeDraft} disabled={!draft.trim()}>Save as Gmail draft</button>
            <button className="btn2" onClick={() => post('/tasks', { title: 'Follow up: ' + t.subject, gmail_thread_id: t.gmail_thread_id }).then(() => setMsg({ ok: 'Task created.' }))}>Mark as task</button></div>
          {d.tone && <details><summary className="meta" style={{ cursor: 'pointer' }}>Your tone and style (Playbook)</summary><div className="md" dangerouslySetInnerHTML={{ __html: md(d.tone) }} /></details>}
        </div>}
      </div>
      <div className="narrow stack">
        {d.org ? <div className="card">
          <div className="between" style={{ alignItems: 'baseline' }}><p className="cap">Account</p><button className="lnk" onClick={() => go('/org/' + d.org.id)}>Open</button></div>
          <div style={{ fontWeight: 600, marginTop: 4 }}>{d.org.name}</div>
          <div className="meta">{d.org.kind}{d.org.since ? ' since ' + d.org.since : ''} · {d.org.threads} conversations{d.org.owner ? ' · owner ' + d.org.owner : ''}</div>
          {d.org.notes && <div className="txt" style={{ marginTop: 6 }}>{d.org.notes}</div>}
          <p className="cap" style={{ marginTop: 12 }}>People</p>
          {d.org.people.slice(0, 6).map((p) => <div key={p.id} className="item"><span><b style={{ fontWeight: 600 }}>{p.name}</b>{p.importance === 'vip' && <span className="tag warn" style={{ marginLeft: 6 }}>VIP</span>}<br /><span className="meta">{p.role || p.email}</span></span><span className="meta">{fmtDate(p.last_ms)}</span></div>)}
          <p className="cap" style={{ marginTop: 12 }}>Recent conversations</p>
          {(d.org.years[0]?.items || []).slice(0, 5).map((x) => <div key={x.gmail_thread_id} className="item"><button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/thread/' + x.gmail_thread_id)}>{x.subject}</button><span className="meta">{fmtDate(x.latest_ms)}</span></div>)}
        </div> : <div className="card meta">No organization matched for this conversation.</div>}
        <div className="card"><p className="cap">Linked tasks</p>
          {d.tasks.length ? d.tasks.map((k) => <div key={k.id} className="item"><span><span className={k.priority}>{k.priority}</span> {k.title}</span><span className="meta">{k.status}</span></div>) : <div className="empty">None</div>}</div>
      </div>
    </div>
    {preview && <div className="overlay" role="dialog" aria-modal="true"><div className="modal">
      <h2 className="h2">Save this draft in Gmail?</h2>
      <div className="meta" style={{ wordBreak: 'break-all' }}>{preview.items[0].description}</div>
      <div className="body">{draft}</div>
      <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn2" onClick={() => setPreview(null)}>Back</button><button className="btn" onClick={run}>Save draft</button></div>
    </div></div>}
  </div>
}
