import React, { useEffect, useState } from 'react'
import { api, post, put, md } from '../lib.js'
import { Hint, Loading } from '../App.jsx'

const KIND = { add: 'Add', change: 'Change', remove: 'Remove' }

// Playbook tab (R198, D94): your standing drafting instructions, and the changes Claude suggests from your comments on AI
// drafts and the edits you make before sending. A suggestion changes the guide only when you accept it.
export function WritingGuide() {
  const [d, setD] = useState(null); const [err, setErr] = useState(null); const [busy, setBusy] = useState(false)
  const [edit, setEdit] = useState(false); const [text, setText] = useState('')
  useEffect(() => { api('/writing-guide').then(setD).catch(setErr) }, [])
  if (!d) return <Loading err={err} />
  const g = d.guide
  const run = (p) => { setBusy(true); setErr(null); return p.then(setD).catch(setErr).finally(() => setBusy(false)) }
  const save = () => run(put('/writing-guide', { body_md: text })).then(() => setEdit(false))

  return <div className="stack">
    <div className="between" style={{ alignItems: 'center' }}>
      <b>Email writing guide <Hint id="pb-guide">
        <span className="hp">Every AI draft follows this guide. Comment on a draft (e.g. <i>less accusatory</i>) or edit it before you send.</span>
        <span className="hp">Claude then suggests changes to the guide. Nothing changes until you accept a suggestion, and old versions are kept.</span></Hint></b>
      <button className="btn2" onClick={() => { setText(g?.body_md || ''); setEdit(!edit) }}>{edit ? 'Cancel' : g ? 'Edit' : 'Write the guide'}</button></div>
    {err && <div className="err">{String(err.message || err)}</div>}

    <div className="card stack" id="guide-suggestions">
      <div className="between" style={{ alignItems: 'center' }}>
        <b>Suggested changes{d.suggestions.length ? ` (${d.suggestions.length})` : ''}</b>
        <button className="btn" disabled={busy || !d.waiting} onClick={() => run(post('/writing-guide/suggest', {}))}
          title="Sends your new comments and edits, with the guide, to Claude">{busy ? 'Reading your comments…' : `Suggest changes${d.waiting ? ` (${d.waiting} new)` : ''}`}</button></div>
      {!d.suggestions.length && <div className="empty">{d.waiting
        ? `${d.waiting} comment${d.waiting === 1 ? '' : 's'} or edit${d.waiting === 1 ? '' : 's'} not read yet. Click Suggest changes, or it runs by itself at 5.`
        : 'No suggestions. Comment on AI drafts, or edit them before you send, and suggestions show up here.'}</div>}
      {d.suggestions.map((s) => <Suggestion key={s.id} s={s} busy={busy} onDecide={(accept, t) => run(post('/writing-guide/suggestions/' + s.id, { accept, text: t }))} />)}
      {d.accepted > 0 && <div className="meta">{d.accepted} accepted so far.</div>}
    </div>

    <div className="card stack">
      {g && <span className="meta">Version {g.version} · {g.updated_at?.slice(0, 10)}</span>}
      {edit ? <><textarea className="ta" rows={18} value={text} aria-label="Writing guide" onChange={(e) => setText(e.target.value)} placeholder="Paste your writing guide (Markdown)" />
        <div><button className="btn" disabled={busy} onClick={save}>Save</button></div></>
        : g?.body_md ? <div className="md" dangerouslySetInnerHTML={{ __html: md(g.body_md) }} />
          : <div className="empty">No guide yet. <b>Write the guide</b> and paste how you want your emails written; every AI draft follows it.</div>}
    </div>

    {d.recent.length > 0 && <div className="card stack"><b>What you told the drafts lately</b>
      {d.recent.map((r, i) => <div key={i} className="meta">{r.at.slice(0, 10)} · {r.kind === 'comment' ? <>comment: <i>{r.text}</i></> : `you edited it before ${r.how === 'sent' ? 'sending' : 'saving to Gmail drafts'}`}{r.read ? '' : ' · new'}</div>)}</div>}
  </div>
}

function Suggestion({ s, busy, onDecide }) {
  const [edit, setEdit] = useState(false); const [t, setT] = useState(s.new_text)
  return <div className="card stack guide-sug" style={{ gap: 6 }}>
    <div><span className="pill on" style={{ cursor: 'default' }}>{KIND[s.kind]}</span> <span className="meta">{s.why}</span></div>
    {s.old_text && <div style={{ textDecoration: s.kind === 'remove' || s.new_text ? 'line-through' : 'none', color: '#b42318' }}>{s.old_text}</div>}
    {s.kind !== 'remove' && (edit ? <textarea className="ta" rows={2} value={t} aria-label="Your wording" onChange={(e) => setT(e.target.value)} />
      : <div style={{ color: '#067647' }}>{s.new_text}</div>)}
    <div className="row">
      <button className="btn" disabled={busy || (s.kind !== 'remove' && !t.trim())} onClick={() => onDecide(true, edit ? t : undefined)}>Accept</button>
      {s.kind !== 'remove' && <button className="btn2" disabled={busy} onClick={() => setEdit(!edit)}>{edit ? 'Use theirs' : 'Edit'}</button>}
      <button className="btn2" disabled={busy} onClick={() => onDecide(false)}>Reject</button></div>
  </div>
}
