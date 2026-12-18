import { useState } from 'react'
import { patch } from './lib.js'

// The task label on a card (Review, Insights): click toggles the task between Open and Done (R141).
// A span, not a button: on Review it sits inside the card's expand button. The click never reaches the card.
export default function TaskTag({ task, onChange }) {
  const [busy, setBusy] = useState(false)
  if (!task?.id) return null
  const done = task.status === 'Done'
  const next = done ? 'Open' : 'Done'
  async function toggle(e) {
    e.stopPropagation(); e.preventDefault()
    if (busy) return
    setBusy(true)
    try { const r = await patch('/tasks/' + task.id, { status: next }); onChange({ ...task, status: r.status || next }) }
    catch { /* the label stays as it was */ } finally { setBusy(false) }
  }
  const label = done ? 'Task ✓ Done' : 'Task · ' + (task.status || 'Open')
  return <span role="button" tabIndex={0} className={'tag tasktag' + (done ? ' ok' : ' warn')} aria-pressed={done}
    title={(task.title ? task.title + ' · ' : '') + 'Click to mark ' + (done ? 'open again' : 'done')}
    style={{ cursor: busy ? 'wait' : 'pointer', opacity: busy ? 0.6 : 1 }}
    onClick={toggle} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') toggle(e) }}>{label}</span>
}
