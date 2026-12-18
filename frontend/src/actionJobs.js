// Approve and run, in the background (D76): the check box closes at once, batches run one after the other, and only a
// problem opens a window (ActionJobs.jsx), on whatever screen the user is. Never retried: a batch whose answer was lost
// may have run.
import { useSyncExternalStore } from 'react'
import { post } from './lib.js'

const KEY = 'om-action-jobs'
const STAYS = ['latest', 'keep']              // the card stays in Review after these
const LOST = 'The connection was lost before the result came. Some of it may have run.'
let jobs = []; let queue = Promise.resolve(); let n = Date.now()
let drafts = {}                               // replies that were not saved: back to the card, with their text
const subs = new Set(); const refreshers = new Set()
try {
  jobs = JSON.parse(sessionStorage.getItem(KEY) || '[]').map((j) => j.state === 'problem' ? j
    : { ...j, state: 'problem', error: 'The page was reloaded before the result came. Some of it may have run.', rows: j.items })
} catch { jobs = [] }
function put(next) {
  jobs = next
  try { sessionStorage.setItem(KEY, JSON.stringify(jobs.filter((j) => ['running', 'problem'].includes(j.state)))) } catch {}
  subs.forEach((f) => f())
}
const set = (id, p) => put(jobs.map((j) => (j.id === id ? { ...j, ...p } : j)))
export const dismissAction = (id) => put(jobs.filter((j) => j.id !== id))
export const useActionJobs = () => useSyncExternalStore((f) => { subs.add(f); return () => subs.delete(f) }, () => jobs)
// Review: called after every batch, before its cards may show again
export const onActionsDone = (f) => { refreshers.add(f); return () => refreshers.delete(f) }
export const takeDrafts = () => { const d = drafts; drafts = {}; return d }
// Conversations a running batch is changing: all of them, and those whose card is hidden meanwhile
export const busyThreads = (js) => new Set(js.filter((j) => j.busy).flatMap((j) => j.items.map((i) => i.id)))
export const hiddenThreads = (js) => new Set(js.filter((j) => j.busy).flatMap((j) => j.items.filter((i) => !STAYS.includes(i.action)).map((i) => i.id)))

window.addEventListener('beforeunload', (e) => { if (jobs.some((j) => j.state === 'running')) { e.preventDefault(); e.returnValue = '' } })

// p: a preview the user approved. bodies: drafts they changed. mine: { thread: { body, msg, instr } } of the reply rows.
export function runActions(p, bodies, mine) {
  const id = ++n
  put([...jobs, { id, state: 'running', busy: true, items: p.items.map((i) => ({ id: i.gmail_thread_id, subject: i.subject, action: i.action, label: i.action_label })) }])
  const body = { batch_id: p.batch_id, confirm_token: p.confirm_token, bodies }
  queue = queue.then(() => run(id, body, mine)).catch(() => {})
}
async function run(id, body, mine) {
  const { items } = jobs.find((j) => j.id === id)
  let r = null; let error = null
  try { r = await post('/actions/execute', body); if (!r?.items) throw new TypeError() }
  catch (e) { r = null; error = e.status && e.status < 500 ? e.message : e.message === 'Sign in required' ? e.message : LOST }
  const done = new Set((r?.items || []).filter((x) => x.result === 'done').map((x) => x.gmail_thread_id))
  const rows = items.filter((i) => !done.has(i.id)).map((i) => {
    const x = r?.items.find((y) => y.gmail_thread_id === i.id)
    return { ...i, why: x ? x.result_detail || x.result : '' }
  })
  rows.forEach((i) => { if (mine[i.id]) drafts = { ...drafts, [i.id]: mine[i.id] } })
  set(id, rows.length || error ? { state: 'problem', error, rows, done: done.size, batch: r?.batch?.id } : { state: 'done', done: done.size, batch: r?.batch?.id })
  // The next batch does not wait for the list to load
  refresh(r).then(() => {
    set(id, { busy: false })
    setTimeout(() => { if (jobs.find((j) => j.id === id)?.state === 'done') dismissAction(id) }, 12000)
  })
}
const refresh = (r) => Promise.all([...refreshers].map((f) => Promise.resolve(f(r)).catch(() => {})))

// Quick buttons on a Review card (R163): Handled / Trash run at once, without the check box. Same preview → confirm
// token → guard path, run here in the background; the Done message has Undo. Returns null when started, else why not.
export async function quickAction(gid, action, messageId) {
  try {
    const p = await post('/actions/preview', { items: [{ gmail_thread_id: gid, action, eligible_message_id: messageId }] })
    if (!p.items[0]?.targets?.length) return 'Nothing to move: it is no longer in the Inbox.'
    runActions(p, {}, {})
    return null
  } catch (e) { return e.message || 'no answer from the app' }
}

// Undo (D78): take back what a batch did. The cards come back on Review; a sent email is never in a batch.
export function undoActions(id) {
  const j = jobs.find((x) => x.id === id)
  if (!j?.batch || j.state === 'undoing') return
  set(id, { state: 'undoing' })
  queue = queue.then(async () => {
    let r = null; let error = null
    try { r = await post('/actions/undo', { batch_id: j.batch }) } catch (e) { error = e.message }
    const bad = (r?.items || []).filter((x) => !x.ok)
    const rows = bad.map((x) => ({ id: x.gmail_thread_id, subject: x.subject, label: 'Undo', why: x.detail }))
    set(id, error || bad.length ? { state: 'problem', title: 'Some actions were not undone', error, rows, done: 0 } : { state: 'undone' })
    await refresh(r)
    setTimeout(() => { if (jobs.find((x) => x.id === id)?.state === 'undone') dismissAction(id) }, 5000)
  }).catch(() => {})
}
