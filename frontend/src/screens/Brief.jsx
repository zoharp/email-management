import React, { useEffect, useState } from 'react'
import Star from '../Star.jsx'
import { api, post, fmtDate } from '../lib.js'
import { go } from '../App.jsx'

const List = ({ title, items, open = true }) => !items?.length ? null : open
  ? <div><b>{title}</b><ul>{items.map((x, i) => <li key={i}>{x}</li>)}</ul></div>
  : <details><summary>{title} ({items.length})</summary><ul>{items.map((x, i) => <li key={i}>{x}</li>)}</ul></details>

// Where the conversation stands, incl. the emails quoted or forwarded inside it (D54). The saved brief shows at once;
// only emails it does not cover yet are added.
export function Brief({ gid }) {
  const [d, setD] = useState(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState(null); const [n, setN] = useState(0)
  useEffect(() => {
    let live = true
    const url = '/threads/' + encodeURIComponent(gid) + '/brief'
    setD(null); setErr(null)
    ;(async () => {
      try {
        const v = await api(url)
        if (!live) return
        setD(v)
        if (!v.pending) return
        setBusy(true)
        const u = await post(url)
        if (live) setD(u)
      } catch (e) { if (live) setErr(e.message) } finally { if (live) setBusy(false) }
    })()
    return () => { live = false }
  }, [gid, n])
  if (!d) return err ? <div className="meta">{err}</div> : null
  if (!d.eligible && !busy && !err) return d.gmail_error ? <div className="meta">Could not read the earlier emails from Gmail.</div> : null
  const b = d.brief
  return <div className="brief" aria-label="Conversation summary">
    <div className="meta"><b style={{ color: '#1A1631' }}>Conversation summary</b>{d.emails ? ` · ${d.emails} emails` : ''}
      {b && ' · updated ' + fmtDate(Date.parse(d.updated_at), true)}
      {busy && <span role="status"> · {b ? (d.new_emails ? `adding ${d.new_emails} new…` : 'checking earlier emails…') : 'reading the conversation…'}</span>}</div>
    {b && <>
      <div><b>Status:</b> {b.status}</div>
      {b.for_me && <div className="me"><b>For you:</b> {b.for_me}</div>}
      {b.waiting_on && <div><b>Waiting on:</b> {b.waiting_on}</div>}
      {b.whats_new && <div><b>Newest:</b> {b.whats_new}</div>}
      <List title="Summary" items={b.summary} />
      <List title="Open items" items={b.open_items} />
      <List title="Key facts" items={b.facts} />
      <List title="Timeline" open={false} items={(b.timeline || []).map((e) => [e.when, e.who].filter(Boolean).join(' · ') + ': ' + e.what)} />
    </>}
    {!b && !busy && !err && d.ai_ready === false && <div className="meta">Add a Claude key for a written summary. The earlier emails are below.</div>}
    {d.related?.length > 0 && <div className="meta">Includes an earlier conversation: {d.related.map((r) =>
      <button key={r.gmail_thread_id} className="lnk" style={{ padding: 0, minHeight: 0, marginRight: 8 }} onClick={() => go('/thread/' + r.gmail_thread_id)}><Star id={r.gmail_thread_id} />{r.subject || '(no subject)'}</button>)}</div>}
    {d.earlier?.length > 0 && <details><summary>Earlier emails inside this one ({d.earlier.length})</summary>
      {d.earlier.map((e, i) => <div key={i} className="old">
        <div className="meta">{[e.who, e.when, e.subject].filter(Boolean).join(' · ') || 'Quoted text'}</div><div className="txt">{e.text}</div></div>)}</details>}
    {d.gmail_error && <div className="meta">Could not read all earlier emails from Gmail. Tried again next time you open this.</div>}
    {err && <div className="row"><span className="err">{err}</span><button className="lnk" onClick={() => setN(n + 1)}>Try again</button></div>}
  </div>
}
