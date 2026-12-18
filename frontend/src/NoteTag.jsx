import React, { useState, useSyncExternalStore } from 'react'
import { api, put } from './lib.js'

// The user's own short note on a conversation (R219): one per conversation, app only (never Gmail, never sent to Claude).
// One map for the whole app { gmail_thread_id: {note, updated_at} }, loaded once and after every save.
let map = {}; let seq = 0; let loaded = false
const subs = new Set()
export const loadNotes = () => {
  const n = ++seq; loaded = true
  return api('/thread-notes').then((x) => { if (n === seq) { map = x; subs.forEach((f) => f()) } }).catch(() => { loaded = false })
}
const subscribe = (f) => { subs.add(f); if (!loaded) loadNotes(); return () => subs.delete(f) }
export const useThreadNote = (id) => useSyncExternalStore(subscribe, () => map[id])

// ＋ Note next to the topic button on a Review card: opens the note box (nothing when the card has a note already).
export function NoteButton({ id, onClick }) {
  const n = useThreadNote(id)
  if (n) return null
  return <button className="tag-add" title="Add a short note to this email (only you see it, in this app)" aria-label="Add note" onClick={onClick}>📝</button>
}

// The note itself, with Edit; `edit` opens the box (Review keeps that per card, the conversation page here).
export function ThreadNote({ id, edit, setEdit, always = false }) {
  const n = useThreadNote(id)
  const [own, setOwn] = useState(false)
  const open = setEdit ? edit : own; const setOpen = setEdit || setOwn
  const [text, setText] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState(null)
  const start = () => { setText(n?.note || ''); setErr(null); setOpen(true) }
  React.useEffect(() => { if (open) { setText(n?.note || ''); setErr(null) } }, [open])  // eslint-disable-line react-hooks/exhaustive-deps
  async function save(value) {
    if (busy) return
    setBusy(true); setErr(null)
    try {
      const r = await put('/thread-notes/' + encodeURIComponent(id), { note: value })
      map = { ...map }; if (r.note) map[id] = r.note; else delete map[id]
      subs.forEach((f) => f()); setOpen(false)
    } catch (e) { setErr('Note not saved: ' + e.message) }
    setBusy(false)
  }
  if (open) return <div className="stack thread-note-edit" style={{ gap: 6 }}>
    <div className="row" style={{ gap: 6, flexWrap: 'nowrap' }}>
      <input className="inp" style={{ flex: 1, minWidth: 0 }} dir="auto" autoFocus maxLength={500} placeholder="Short note, e.g. waiting for the PO, call Maor Thursday" aria-label="Note on this email"
        value={text} disabled={busy} onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); setOpen(false) } else if (e.key === 'Enter') save(text) }} />
      <button className="btn small" disabled={busy} onClick={() => save(text)}>Save note</button>
      <button className="btn2 small" disabled={busy} onClick={() => setOpen(false)}>Cancel</button>
      {n && <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} disabled={busy} onClick={() => save('')}>Remove</button>}
    </div>
    {err && <div className="err">{err}</div>}
  </div>
  if (!n) return always ? <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12, alignSelf: 'flex-start' }} onClick={start}>📝 Add note</button> : null
  return <div className="thread-note" dir="auto" title={'Your note · ' + n.updated_at.slice(0, 16) + ' UTC'}>
    <span aria-hidden="true">📝 </span><span className="thread-note-text">{n.note}</span>
    <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12, marginLeft: 8 }} aria-label="Edit note" onClick={start}>Edit</button>
  </div>
}
