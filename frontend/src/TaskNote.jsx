import React, { useState } from 'react'
import { patch } from './lib.js'

// The user's own note on a task (tasks.notes, app only). Used in Tasks and in the conversation side panel.
export default function TaskNote({ task, onSaved }) {
  const [text, setText] = useState(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState(null)   // text null = not editing
  async function save() {
    if (busy) return
    setBusy(true); setErr(null)
    try { await patch('/tasks/' + task.id, { notes: text.trim() }); await onSaved(); setText(null) } catch (e) { setErr('Note not saved: ' + e.message) }
    setBusy(false)
  }
  if (text === null) return <div className="row" style={{ flexWrap: 'nowrap', alignItems: 'flex-start' }}>
    {task.notes && <div className="task-note" dir="auto" title="Your note (only you see it, in this app)" style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', fontSize: 13, minWidth: 0 }}>{task.notes}</div>}
    <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12, flex: 'none' }} aria-label={(task.notes ? 'Edit note: ' : 'Add note: ') + task.title}
      onClick={() => setText(task.notes || '')}>{task.notes ? 'Edit note' : '+ Add note'}</button></div>
  return <div className="stack" style={{ gap: 6 }}>
    <textarea className="ta" rows={3} dir="auto" autoFocus placeholder="Note" aria-label="Task note" value={text} disabled={busy} onChange={(e) => setText(e.target.value)}
      onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); setText(null); setErr(null) } else if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) save() }} />
    <div className="row"><button className="btn" disabled={busy} onClick={save}>Save note</button><button className="btn2" disabled={busy} onClick={() => { setText(null); setErr(null) }}>Cancel</button></div>
    {err && <div className="err">{err}</div>}
  </div>
}
