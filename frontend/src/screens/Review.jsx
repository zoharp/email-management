import React, { useEffect, useMemo, useRef, useState } from 'react'
import Recipients from '../Recipients.jsx'
import { TeamTag } from '../TeamTag.jsx'
import Star from '../Star.jsx'
import YearLine from '../YearLine.jsx'
import { api, post, ACTIONS, actionLabel, fmtDate, fmtAgo, gmailLink, syncBody } from '../lib.js'
import TaskTag from '../TaskTag.jsx'
import { useNav } from '../nav.jsx'
import { go, Hint, Loading, Prio } from '../App.jsx'
import { PlanOnHome } from './Home.jsx'
import { TeachButton } from './Teach.jsx'
import { Brief } from './Brief.jsx'
import { ReplyPanel, approveSend, canMoveHandled, inboxNow, keepFinal, lastAiMode, moveAfterSend } from './Reply.jsx'
import { RecipientInput } from '../Mention.jsx'
import { KIND, RemindLink, when } from './ComingUp.jsx'
import { Amounts, ChargeTag } from '../ChargeTag.jsx'
import { TopicTags, useThreadTopics, useTopicMap } from '../TopicTag.jsx'
import { NoteButton, ThreadNote } from '../NoteTag.jsx'
import { CustomerTags, useThreadCustomers } from '../CustomerTag.jsx'
import { CustomerBrief } from './CustomerBrief.jsx'
import { AddToTopic } from './Topics.jsx'
import { busyThreads, hiddenThreads, onActionsDone, quickAction, runActions, takeDrafts, useActionJobs } from '../actionJobs.js'
import { EmailBody, EmailView, PlainText } from '../EmailBody.jsx'
import { Attachments } from '../Attachments.jsx'
import { Addrs } from '../RecipLogo.jsx'

// Files of every email in the conversation, newest first (R196). files === null: not known yet, read from Gmail on show.
const nFiles = (i) => (i.attachments || []).reduce((n, m) => n + (m.files ? m.files.length : 0), 0)
function CardFiles({ item }) {
  const list = item.attachments || []
  if (!list.length) return null
  return <div className="stack cardfiles" style={{ gap: 4 }} aria-label="Files in this conversation">
    {list.map((m) => <div key={m.message_id}>
      {m.files?.length > 0 && (list.length > 1 || m.message_id !== item.eligible_message_id) && <div className="meta">{m.from} · {fmtDate(m.ms, true)}</div>}
      <Attachments id={m.message_id} list={m.files} />
    </div>)}
  </div>
}

const RANGES = [['today', 'Today'], ['7d', 'Last 7 days'], ['30d', 'Last 30 days'], ['90d', 'Last 90 days'], ['backlog', 'All Inbox']]
const DAYS = { '7d': 7, '30d': 30, '90d': 90 }

// Priority = the server's order (P1 first, newest first inside each); the others go by the date shown on the card
const SORTS = [['priority', 'Priority'], ['newest', 'Newest'], ['oldest', 'Oldest']]
const inOrder = (xs, by) => by === 'priority' ? xs : [...xs].sort((a, b) => (by === 'newest' ? b.date_ms - a.date_ms : a.date_ms - b.date_ms))

// The last range, filter and order are remembered on this device (localStorage)
const stored = (key, ok, dflt) => { try { const v = localStorage.getItem(key); return ok(v) ? v : dflt } catch { return dflt } }
const keep = (key, v) => { try { localStorage.setItem(key, v) } catch {} }
const MOVE_KEY = 'om-review-send-handled'   // Send rows: move to Handled after sending (your last choice, default yes)

export default function Review({ status }) {
  const [range, setRangeRaw] = useState(() => stored('om-review-range', (v) => RANGES.some(([k]) => k === v), 'today'))
  const setRange = (v) => { keep('om-review-range', v); setRangeRaw(v) }
  const [data, setData] = useState(null); const [err, setErr] = useState(null)
  const [choice, setChoice] = useNav('choice', {}); const [sel, setSel] = useNav('sel', {}); const [open, setOpen] = useNav('open', {}); const [exp, setExp] = useNav('exp', {}); const [ai, setAi] = useState({})
  const [instr, setInstr] = useNav('instr', {}); const [filter, setFilterRaw] = useState(() => stored('om-review-filter', (v) => !!v, 'all'))
  const setFilter = (v) => { keep('om-review-filter', v); setFilterRaw(v) }
  const [sort, setSortRaw] = useState(() => stored('om-review-sort', (v) => SORTS.some(([k]) => k === v), 'priority'))
  const setSort = (v) => { keep('om-review-sort', v); setSortRaw(v) }
  const [rule, setRule] = useState({})
  const [noteEd, setNoteEd] = useState({})   // the note box open per card (R219)
  const [opts, setOpts] = useState(null); const [hand, setHand] = useState({}); const [made, setMade] = useState({})
  const [preview, setPreview] = useState(null); const [result, setResult] = useState(null); const [busy, setBusy] = useState(false)
  const [reply, setReply] = useNav('reply', {})   // cards with the reply box open
  const [edits, setEdits] = useNav('edits', {})   // drafts you changed in the check box: kept until saved in Gmail
  // Draft reply rows: Reply / Reply all, people added to To / Cc, and Send + Move to Handled instead of a Gmail draft
  const [rto, setRto] = useNav('rto', {})
  const rOf = (id) => rto[id] || { send: stored('om-review-send', () => true, '0') === '1' && !!status?.gmail_can_send }
  const setR = (id, ch) => { const n = { ...rOf(id), ...ch }; if ('send' in ch) keep('om-review-send', ch.send ? '1' : '0'); setRto((r) => ({ ...r, [id]: n })) }
  const whoOf = (id) => { const r = rOf(id); return { reply_all: !!r.all, extra_to: r.to?.length ? r.to : undefined, extra_cc: r.cc?.length ? r.cc : undefined } }
  const sendRow = (i) => i.action === 'reply' && !!status?.gmail_can_send && !!rOf(i.gmail_thread_id).send

  const first = useRef(true)   // Back brings the ticks and choices along; a range change or a run clears them
  const seq = useRef(0)        // only the newest load is shown
  const pathOf = () => {
    let path = '/review'
    if (range === 'backlog') path += '?scope=backlog'
    if (DAYS[range] && status) {
      const end = new Date(status.today + 'T12:00:00'); const start = new Date(end); start.setDate(end.getDate() - (DAYS[range] - 1))
      path += `?start=${start.toISOString().slice(0, 10)}&end=${status.today}`
    }
    if (range === 'today' && status) path += `?date=${status.today}`
    return path
  }
  const load = () => {
    const k = ++seq.current
    setData(null); setErr(null)
    api(pathOf()).then((d) => { if (k !== seq.current) return; setData(d); if (first.current) first.current = false; else { setChoice({}); setSel({}) } }).catch((e) => { if (k === seq.current) setErr(e) })
  }
  // Approved actions run in the background. When they finish the list is read again quietly: ticks and open cards stay.
  const jobs = useActionJobs()
  const restoreDrafts = () => {
    const d = Object.entries(takeDrafts())
    if (!d.length) return
    setEdits((e) => ({ ...e, ...Object.fromEntries(d) }))
    setInstr((s) => ({ ...s, ...Object.fromEntries(d.map(([id, x]) => [id, x.instr])) }))
  }
  const afterRun = async (r) => {
    restoreDrafts()
    const done = new Map((r?.items || []).filter((x) => x.result === 'done').map((x) => [x.gmail_thread_id, x.action]))
    setChoice((c) => Object.fromEntries(Object.entries(c).filter(([id, a]) => a === 'keep' || done.get(id) !== a)))
    const k = ++seq.current
    try { const d = await api(pathOf()); if (k === seq.current) { setData(d); setErr(null) } }
    catch {
      if (k === seq.current) setData((d) => d && { ...d, items: d.items.filter((i) => !['handled', 'trash', 'trash_thread'].includes(done.get(i.gmail_thread_id))) })
    }
  }
  const refresh = async () => {        // read the list again quietly (a new rule changed the cards)
    const k = ++seq.current
    try { const d = await api(pathOf()); if (k === seq.current) { setData(d); setErr(null) } } catch {}
  }
  // Moved to Trash / Handled in Gmail (or elsewhere) since the list was read: drop those cards quietly after each
  // update. Nothing new is added here (new mail waits for Show), ticks and open cards stay (R148).
  const prune = async () => {
    const k = seq.current
    try {
      const d = await api(pathOf())
      if (k !== seq.current) return
      const still = new Set(d.items.map((i) => i.gmail_thread_id))
      setData((x) => x && { ...x, items: x.items.filter((i) => still.has(i.gmail_thread_id)) })
    } catch {}
  }
  const after = useRef(null); after.current = afterRun
  const pruneRef = useRef(null); pruneRef.current = prune
  useEffect(() => { restoreDrafts(); return onActionsDone((r) => after.current(r)) }, [])
  useEffect(() => {
    post('/sync', syncBody({ quiet: true })).then((x) => { if (!x.skipped) window.dispatchEvent(new Event('om-sync')) }).catch(() => {})   // quick update on open
    const f = () => pruneRef.current(); window.addEventListener('om-synced', f); return () => window.removeEventListener('om-synced', f)
  }, [])
  useEffect(() => { if (status) load() }, [range, status?.today])
  const loadOpts = () => api('/handling/options').then(setOpts).catch(() => {})
  useEffect(() => { loadOpts() }, [])
  // The picked action is saved at once (a refresh keeps it). It runs only after Review actions and your approval.
  const pick = async (i, action) => {
    const id = i.gmail_thread_id
    const drop = (c) => { if (c[id] !== action) return c; const n = { ...c }; delete n[id]; return n }
    setChoice((c) => ({ ...c, [id]: action }))
    try {
      await api('/review/choice', { method: 'POST', keepalive: true, body: { gmail_thread_id: id, message_id: i.eligible_message_id, action } })
      setData((d) => d && { ...d, items: d.items.map((x) => x.gmail_thread_id === id ? { ...x, choice: action } : x) })
    } catch (e) { setChoice(drop); setResult({ error: 'Your choice was not saved: ' + e.message }) }
  }
  // After Handle / Apply: show the user's choice on the card at once (the next Review load reads it from the server)
  const saveHandling = async (i, body) => {
    const r = await post('/handling', { gmail_thread_id: i.gmail_thread_id, subject: i.subject, source_message_id: i.eligible_message_id, ...body })
    setHand((h) => ({ ...h, [i.gmail_thread_id]: { priority: r.priority, owners: r.owners, work_type: r.work_type, topic_key: r.topic_key } }))
    if (r.remembered || body.topic || body.work_type) loadOpts()
    return r
  }
  // AI topic + one-line description for cards that only have the plain one (cached per conversation on the server)
  useEffect(() => {
    if (!data?.ai_summaries) return
    // Cards headed for Trash / Handled keep the plain summary: no Claude call for mail you only clear away (D85)
    const ids = data.items.filter((i) => i.engine === 'plain' && !ai[i.gmail_thread_id] && !['trash', 'handled'].includes(i.choice || i.disposition))
      .map((i) => i.gmail_thread_id).slice(0, 60)
    if (!ids.length) return
    let live = true
    post('/review/summaries', { gmail_thread_ids: ids }).then((r) => { if (live) setAi((a) => ({ ...a, ...r.items })) }).catch(() => {})
    return () => { live = false }
  }, [data])

  const hiding = hiddenThreads(jobs); const running = busyThreads(jobs)
  const items = useMemo(() => (data?.items || []).filter((i) => !hiding.has(i.gmail_thread_id)).map((i) => {
    const h = hand[i.gmail_thread_id]
    const x = h ? { ...i, handling: h, suggested: null, priority: h.priority || i.priority, owner: h.owners || i.owner } : i
    const task = made[i.gmail_thread_id] || x.task
    // A task or your own handling means it matters: a Trash suggestion becomes Keep in Inbox (your own pick still wins)
    const disposition = x.disposition === 'trash' && (task?.id || x.handling) ? 'keep' : x.disposition
    return { ...x, task, disposition, action: choice[i.gmail_thread_id] || i.choice || disposition }
  }), [data, choice, hand, made, jobs])
  const counts = useMemo(() => items.reduce((c, i) => ({ ...c, [i.action]: (c[i.action] || 0) + 1 }), {}), [items])
  // A remembered filter with nothing in this range shows All (its pill is hidden), and comes back when it has rows again
  const f = filter !== 'all' && counts[filter] ? filter : 'all'
  const byAction = f === 'all' ? items : items.filter((i) => i.action === f)
  // Topic filter (R179): click a topic to hide its cards, click again to show them. A card stays while any of its
  // topics is shown. The hidden topics are remembered on this device.
  const topicMap = useTopicMap()
  const [offTopics, setOffRaw] = useState(() => { try { return new Set(JSON.parse(localStorage.getItem('om-review-topics-off') || '[]')) } catch { return new Set() } })
  const setOff = (s) => { keep('om-review-topics-off', JSON.stringify([...s])); setOffRaw(s) }
  const topicKeys = (i) => { const ts = topicMap[i.gmail_thread_id] || []; return ts.length ? ts.map((t) => t.key) : [NO_TOPIC] }
  const shown = inOrder(offTopics.size ? byAction.filter((i) => topicKeys(i).some((k) => !offTopics.has(k))) : byAction, sort)
  const picked = items.filter((i) => sel[i.gmail_thread_id])

  // Quick Handled / Trash (R163): runs at once in the background, the card hides while it runs, Undo on the Done message
  const writesOff = status?.mode === 'live' && !status.live_writes_allowed
  async function quick(i, action) {
    const id = i.gmail_thread_id
    setResult(null); setSel((s) => { const n = { ...s }; delete n[id]; return n })
    const why = await quickAction(id, action, i.eligible_message_id)
    if (why) setResult({ error: (action === 'trash' ? 'Not moved to Trash: ' : 'Not moved to Handled: ') + why })
  }
  // Sent with Move to Handled ticked: the card leaves the list, like after Review actions. The page stays where you
  // are (R225): the message floats at the bottom instead of jumping to the top of the page.
  const [sent, setSent] = useState(null)
  useEffect(() => { if (!sent) return; const t = setTimeout(() => setSent(null), 8000); return () => clearTimeout(t) }, [sent])
  function sentAndMoved(id, text) {
    setData((d) => d && { ...d, items: d.items.filter((i) => i.gmail_thread_id !== id) })
    setSel((s) => { const n = { ...s }; delete n[id]; return n }); setSent(text)
  }
  async function doPreview() {
    setBusy(true); setResult(null)
    try {
      // Reply rows: the AI writes each draft from your instruction (same as the conversation page); template only without a key
      // rids: the AI draft of each row, so the text you approve or send teaches the writing guide (R198)
      const bodies = {}; const rids = {}
      await Promise.all(picked.filter((i) => i.action === 'reply').map(async (i) => {
        const id = i.gmail_thread_id; const e = edits[id]
        if (e && e.msg === i.eligible_message_id && e.instr === (instr[id] || '')) { bodies[id] = e.body; if (e.rid) rids[id] = e.rid; return }
        try {
          const r = await post('/drafts/write', { gmail_thread_id: id, instruction: (instr[id] || '').trim() || 'Answer what they asked.', mode: lastAiMode(), ...whoOf(id) })
          bodies[id] = r.body; if (r.engine !== 'template') rids[id] = r.request_id
        } catch { bodies[id] = defaultDraft(i, instr[id]) }
      }))
      // Send rows never join the batch: each is its own email, sent only by its own Send now (D70)
      const rows = picked.filter((i) => !sendRow(i))
      const p = rows.length ? await post('/actions/preview', { items: rows.map((i) => ({
        gmail_thread_id: i.gmail_thread_id, action: i.action, eligible_message_id: i.eligible_message_id,
        ...(i.action === 'reply' ? { draft_body: bodies[i.gmail_thread_id], ...whoOf(i.gmail_thread_id) } : {}),
        task: i.action === 'follow' ? { title: i.next_action || 'Follow up: ' + i.subject, priority: i.priority } : undefined,
      })) }) : { items: [] }
      const sends = {}
      for (const i of picked.filter(sendRow)) {   // one after the other: the server shares one database connection
        const id = i.gmail_thread_id
        try {
          const out = await post('/send/preview', { gmail_thread_id: id, parent_id: i.eligible_message_id, body: bodies[id], ...whoOf(id) })
          sends[id] = { out, base: bodies[id], text: bodies[id], inbox: await inboxNow(id, i.eligible_message_id), msg: i.eligible_message_id, subject: i.subject, move: stored(MOVE_KEY, (v) => v === '0' || v === '1', '1') === '1' }
        } catch (e) { sends[id] = { text: bodies[id], subject: i.subject, msg: i.eligible_message_id, error: e.message } }
      }
      const batch = Object.fromEntries(Object.entries(bodies).filter(([id]) => !sends[id]))
      setPreview({ ...p, bodies: batch, shown: { ...batch }, sends, rids })
    } catch (e) { setResult({ error: e.message }) } finally { setBusy(false) }
  }
  // Keep latest only: in every shown conversation the newest stays, all older Inbox emails go to Handled (no ticking).
  // Same check box and approval; the suggested action of each card is not touched. Trash / Handled rows have their own step.
  const long = shown.filter((i) => i.older_inbox > 0 && !running.has(i.gmail_thread_id) && !['trash', 'handled'].includes(i.action))
  const longOlder = long.reduce((n, i) => n + i.older_inbox, 0)
  async function tidy() {
    setBusy(true); setResult(null)
    try {
      const p = await post('/actions/preview', { items: long.map((i) => ({
        gmail_thread_id: i.gmail_thread_id, action: 'latest', eligible_message_id: i.eligible_message_id })) })
      setPreview({ ...p, bodies: {}, shown: {} })
    } catch (e) { setResult({ error: e.message }) } finally { setBusy(false) }
  }
  // Task done: conversations whose task is Done (none open) can go to Handled in one go. The button sets them to
  // Move to Handled and ticks them; nothing changes in Gmail until Review actions and your approval (R153).
  const doneTask = items.filter((i) => i.task?.status === 'Done' && !running.has(i.gmail_thread_id))
  const doneLeft = doneTask.filter((i) => !(sel[i.gmail_thread_id] && i.action === 'handled'))
  const [doneOpen, setDoneOpen] = useState(false)
  function pickDone() {
    doneTask.forEach((i) => { if (i.action !== 'handled') pick(i, 'handled') })
    setSel((s) => ({ ...s, ...Object.fromEntries(doneTask.map((i) => [i.gmail_thread_id, true])) }))
    if (filter !== 'all' && filter !== 'handled') setFilter('handled')
  }
  // Approved: the window closes at once and the batch runs in the background (actionJobs.js). A problem opens a window.
  function doRun() {
    const changed = Object.fromEntries(Object.entries(preview.bodies).filter(([id, b]) => b !== preview.shown[id]))
    const mine = Object.fromEntries(Object.entries(preview.bodies).map(([id, body]) =>
      [id, { body, msg: items.find((i) => i.gmail_thread_id === id)?.eligible_message_id, instr: instr[id] || '', rid: preview.rids?.[id] }]))
    Object.entries(preview.bodies).forEach(([id, body]) => keepFinal(preview.rids?.[id], body, 'draft'))
    const gone = new Set(preview.items.filter((i) => i.action !== 'latest').map((i) => i.gmail_thread_id))
    const without = (o) => Object.fromEntries(Object.entries(o).filter(([id]) => !gone.has(id)))
    const left = Object.fromEntries(Object.entries(preview.sends || {}).filter(([, s]) => s.state !== 'sent'))
    setEdits(without); setSel(without); setResult(null)
    setPreview(Object.keys(left).length ? { items: [], bodies: {}, shown: {}, sends: left } : null)
    runActions(preview, changed, mine)
  }

  const editDraft = (id, body) => {
    const i = items.find((x) => x.gmail_thread_id === id)
    setPreview((p) => ({ ...p, bodies: { ...p.bodies, [id]: body } }))
    setEdits((e) => ({ ...e, [id]: { body, msg: i?.eligible_message_id, instr: instr[id] || '', rid: preview?.rids?.[id] } }))
  }
  const emptyDraft = !!preview && Object.values(preview.bodies || {}).some((b) => !b.trim())
  const setSend = (id, ch) => setPreview((p) => p && ({ ...p, sends: { ...p.sends, [id]: { ...p.sends[id], ...ch } } }))
  // Send + Move to Handled (one email, your click): the text you see goes out with the earlier emails quoted under it,
  // to the people shown. Edited text gets a fresh server copy first (same people), then that copy is sent.
  async function sendOne(id) {
    const s = preview.sends[id]
    setSend(id, { state: 'sending', error: null })
    try {
      let out = s.out
      if (s.text !== s.base) {
        out = await post('/send/preview', { gmail_thread_id: id, parent_id: s.msg, body: s.text, ...whoOf(id) })
        setSend(id, { out, base: s.text })
      }
      const r = await approveSend(out)
      if (r.status !== 'sent') { setSend(id, { state: null, error: r.detail || 'Not sent.' }); return }
      keepFinal(preview.rids?.[id], s.text, 'sent')
      const ok = 'Sent to ' + [...r.to, ...r.cc].join(', ') + '.'
      const why = !s.move ? null : !canMoveHandled(status) ? 'Gmail changes are off (Settings)' : s.inbox.length ? await moveAfterSend(id, s.msg, s.inbox) : null
      const clear = (o) => { const n = { ...o }; delete n[id]; return n }
      setSel(clear); setEdits(clear); setRto(clear); setInstr(clear)
      if (s.move && !why) setData((d) => d && { ...d, items: d.items.filter((i) => i.gmail_thread_id !== id) })
      setSend(id, { state: 'sent', ok: !s.move ? ok + ' It stays in the Inbox.' : why ? ok : ok + ' Moved to 0. Handled.', error: why && 'Sent, but Move to Handled did not finish: ' + why + '.' })
    } catch (e) {
      setSend(id, { state: null, error: e.status && e.status < 500 ? e.message : 'No answer from the app, so the email may or may not have been sent. Look in Gmail Sent before you send it again.' })
    }
  }
  const sends = Object.entries(preview?.sends || {})

  return <div className="stack">
    <div className="between">
      <div><h1 className="h1">Review <Hint id="review"><span className="hp">One card per conversation: what it is about and what they want. Tap a card for details and <b>Reply</b>, check the <b>suggested action</b>, tick rows, then <b>Review actions</b>. Nothing changes in Gmail until you approve.</span><span className="hp">To save Claude cost, newsletters, notices, meeting invites, junk and cards set to <b>Trash</b> or <b>Handled</b> keep a plain summary (subject and first sentence).</span><span className="hp"><b>📝</b> on a card adds a short note of your own; it stays in the app, not in Gmail.</span>{data?.items?.some((i) => i.sales) && <span className="hp"><b>💼 Sales? Add</b> on a card: it may be about selling to a new customer. <b>Add</b> puts it in the Sales topic; <b>✕</b> means not sales and it is not asked again. Hover over it to see why.</span>}</Hint></h1>
        <div className="meta">{status ? new Date(status.today + 'T12:00:00').toLocaleDateString('en-US', { weekday: 'long', month: 'short', day: 'numeric' }) : ''} · Inbox, not yet Handled · {items.length} conversations</div></div>
      <div className="pills" role="group" aria-label="Date range">{RANGES.map(([k, l]) => <button key={k} className={'pill' + (range === k ? ' on' : '')} onClick={() => setRange(k)}>{l}</button>)}</div>
    </div>
    {data?.coverage === 'incomplete' && <div className="warnbox">The last sync did not finish. Some mail may be missing.</div>}
    {result?.ok && <div className="ok">{result.ok}</div>}
    {result?.error && <div className="err">{result.error}</div>}
    {sent && <div className="toasts sent-toast" aria-live="polite"><div className="toast busy" id="review-sent"><span>✓ {sent}</span>
      <button className="toastx" aria-label="Dismiss message" onClick={() => setSent(null)}>✕</button></div></div>}
    <div className="pills" role="group" aria-label="Filter by action">
      <button className={'pill' + (f === 'all' ? ' on' : '')} onClick={() => setFilter('all')}>All · {items.length}</button>
      {ACTIONS.filter(([k]) => counts[k]).map(([k, l]) => <button key={k} className={'pill' + (f === k ? ' on' : '')} onClick={() => setFilter(k)}>{l} · {counts[k]}</button>)}
    </div>
    <div className="review-bar">
      {items.length > 1 && <div className="row" role="group" aria-label="Order" style={{ alignItems: 'center' }}>
        <span className="meta">Order by</span>
        {SORTS.map(([k, l]) => <button key={k} className={'pill' + (sort === k ? ' on' : '')} aria-pressed={sort === k} onClick={() => setSort(k)}>{l}</button>)}
      </div>}
      {data && <TopicFilter items={byAction} topicMap={topicMap} off={offTopics} setOff={setOff} />}
    </div>
    {long.length > 0 && <div className="sugg">
      <span>{longOlder} older email{longOlder === 1 ? '' : 's'} in {long.length} conversation{long.length === 1 ? '' : 's'} still in your Inbox</span><span style={{ flex: 1 }} />
      <button className="btn" disabled={busy} title="The newest email of each conversation stays in the Inbox. The older ones go to 0. Handled, after you approve." onClick={tidy}>Keep latest only</button>
    </div>}
    {doneLeft.length > 0 && <div className="sugg">
      <button className="lnk done-toggle" aria-expanded={doneOpen} onClick={() => setDoneOpen(!doneOpen)}>{doneOpen ? '▾' : '▸'} {doneTask.length} conversation{doneTask.length === 1 ? '' : 's'} with a task marked Done</button><span style={{ flex: 1 }} />
      <button className="btn" disabled={busy} title="Sets them to Move to 0. Handled and ticks them. Then click Review actions to approve." onClick={pickDone}>Select for Handled</button>
      {doneOpen && <ul className="done-list" aria-label="Conversations with a task marked Done">
        {doneTask.map((i) => <li key={i.gmail_thread_id}>
          <button className="lnk" onClick={() => go('/thread/' + i.gmail_thread_id)}>{i.subject || '(no subject)'}</button>
          <span className="meta"> · {i.from || i.from_email} · {fmtDate(i.date_ms, true)}</span>
          {i.task?.id && <> · <button className="lnk" title="Open the task" onClick={() => go('/tasks/' + i.task.id)}>Task ✓ {i.task.title}</button></>}
        </li>)}
      </ul>}
    </div>}
    {data && shown.length > 0 && (() => {
      const all = shown.every((i) => sel[i.gmail_thread_id]); const some = !all && shown.some((i) => sel[i.gmail_thread_id])
      const toggle = () => { const n = { ...sel }; shown.forEach((i) => { if (all) delete n[i.gmail_thread_id]; else n[i.gmail_thread_id] = true }); setSel(n) }
      return <label className="row" style={{ gap: 10, alignItems: 'center', padding: '0 14px', cursor: 'pointer' }}>
        <input type="checkbox" checked={all} ref={(el) => { if (el) el.indeterminate = some }} onChange={toggle} aria-label="Select all on this page" style={{ width: 20, height: 20 }} />
        <span className="meta">{all ? 'Unselect all' : 'Select all'} {shown.length}{f !== 'all' ? ' · ' + actionLabel(f) : ''}</span>
      </label>
    })()}
    {!data ? <Loading err={err} /> : shown.length === 0 ? <div className="empty">{byAction.length ? <>The hidden topics cover every card here. <button className="linkbtn" onClick={() => setOff(new Set())}>Show all topics</button></> : 'Nothing to review here. Inbox zero for this range.'}</div> :
      shown.map((i) => {
        const id = i.gmail_thread_id; const on = !!sel[id]
        const ex = !!exp[id]; const sm = ai[id] || i
        return <div key={id} className={'card' + (on ? ' sel' : '')}>
          <div className="row" style={{ alignItems: 'flex-start', flexWrap: 'nowrap' }}>
            <input type="checkbox" checked={on} onChange={() => setSel({ ...sel, [id]: !on })} aria-label={'Select ' + (sm.topic || i.subject)} style={{ width: 20, height: 20, marginTop: 2, flexShrink: 0 }} />
            <div style={{ flex: 1, minWidth: 0 }} className="stack" >
              <div className="rv-head">
                <button className="rv-sum" aria-expanded={ex} onClick={() => setExp({ ...exp, [id]: !ex })}>
                  <span className="row" style={{ gap: 6, alignItems: 'center', fontSize: 13, fontWeight: 600, color: '#1A1631', margin: '0 0 4px', alignSelf: 'flex-start', background: '#F1EEFB', padding: '3px 10px', borderRadius: 8 }}>{i.from || i.from_email}{i.vip && <span className="tag warn">VIP</span>}</span>
                  <span className="rv-topic"><Star id={id} toggle /><Prio p={i.priority} knot={sm.topic || i.subject} /> {sm.topic && sm.topic !== i.subject && <span className="ai-mark" title="Title written by AI from the email. Open the card to see the real subject.">✨ AI</span>}{sm.topic}
                    <CustomerTags id={id} />
                    {i.replied_ms && <span className="tag ok" title={'You replied ' + fmtDate(i.replied_ms, true)}>Already Replied</span>}
                    {i.handling?.owners && <span className="tag ok">→ {i.handling.owners}</span>}
                    <TaskTag task={i.task} onChange={(t) => setMade((m) => ({ ...m, [id]: t }))} />
                    {i.reminder && <span className="tag warn" title="In Tasks → Coming up">{(KIND[i.reminder.kind] || KIND.other)[0]} {when(i.reminder)}</span>}
                    {i.charge && <ChargeTag c={i.charge} />}
                    {i.unread && <span className="tag">Unread</span>}</span>
                  {sm.gist && <span className="rv-gist"><Amounts text={sm.gist} /></span>}
                  <span className="meta" style={{ overflowWrap: 'anywhere' }}>From: <b style={{ color: '#1A1631', fontWeight: 600 }}>{i.from || i.from_email}</b><TeamTag email={i.from_email} />{i.from_email && i.from_email !== i.from ? ' <' + i.from_email + '>' : ''}{i.org ? ' · ' + i.org : ''} · {fmtDate(i.date_ms, true)} · <span className={fmtAgo(i.date_ms) === 'today' ? 'agoToday' : undefined}>{fmtAgo(i.date_ms)}</span><YearLine ms={i.date_ms} />{i.messages > 1 ? ' · ' + i.messages + ' msgs' : ''}{i.older_inbox > 0 ? ' · ' + (i.older_inbox + 1) + ' in Inbox' : ''}{nFiles(i) ? <span className="filecount" title="Files attached in this conversation"> · 📎 {nFiles(i)}</span> : null}</span>
                  <Recipients r={i.rcpt} />
                </button>
                <div className="rv-side">
                  <WorkTypeTag id={id} name={i.handling?.work_type} />
                  <TopicTags id={id} customers={false} /><SalesAsk id={id} s={i.sales} /><AddTopicButton id={id} subject={i.subject} /><NoteButton id={id} onClick={() => setNoteEd({ ...noteEd, [id]: true })} />
                </div>
                <div className="rv-act">
                  <button className="rv-quick" disabled={writesOff || running.has(id)} title={writesOff ? 'Live Gmail changes are off (Settings)' : 'Move to 0. Handled now. Undo on the Done message.'} aria-label={'Move to Handled: ' + (sm.topic || i.subject)} onClick={() => quick(i, 'handled')}>✓ Handled</button>
                  <button className="rv-quick trash" disabled={writesOff || running.has(id)} title={writesOff ? 'Live Gmail changes are off (Settings)' : 'Move to Trash now. Undo on the Done message.'} aria-label={'Move to Trash: ' + (sm.topic || i.subject)} onClick={() => quick(i, 'trash')}>🗑 Trash</button>
                  <select className="sel" value={i.action} aria-label="Action" onChange={(e) => pick(i, e.target.value)}>
                    {ACTIONS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
                  <button className="rv-chev" aria-label={ex ? 'Collapse' : 'Expand'} aria-expanded={ex} onClick={() => setExp({ ...exp, [id]: !ex })}>{ex ? '▴' : '▾'}</button>
                </div>
              </div>
              {i.suggested && <Suggestion s={i.suggested} onApply={() => saveHandling(i, {
                priority: i.suggested.priority, owners: i.suggested.owners, work_type: i.suggested.name, topic: i.suggested.topic_title || i.suggested.topic_key || '' })} />}
              <ThreadNote id={id} edit={!!noteEd[id]} setEdit={(v) => setNoteEd((m) => ({ ...m, [id]: v }))} />
              {ex && <div className="rv-detail">
                <div className="rv-mail">
                  <div className="rv-mailhead">
                    <span className="subj-label" title="The subject line as the sender wrote it">Subject</span>
                    <button className="subj" onClick={() => go('/thread/' + id)}>{i.subject || '(no subject)'}</button>
                    <div className="meta">{i.from_email} · {i.org ? <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => go('/org/' + i.org_id)}>{i.org}</button> : '—'} · {fmtDate(i.date_ms, true)} · {i.messages} msg
                      {i.latest_activity && <> · latest: {i.latest_activity.direction === 'out' ? 'you' : i.latest_activity.from}</>}</div>
                  </div>
                  {i.summary && <div className="rv-mailbody txt"><Amounts text={i.summary} /></div>}
                </div>
                <dl className="rv-facts">
                  {i.next_action && <><dt>Next</dt><dd>{i.next_action}</dd></>}
                  {i.owner && <><dt>Owner</dt><dd>{i.owner}</dd></>}
                  <dt>Why</dt><dd>{i.action === i.disposition ? i.reason : 'Your choice (suggested: ' + actionLabel(i.disposition) + ')'}</dd>
                  {i.replied_ms && <><dt>Already replied</dt><dd>{fmtDate(i.replied_ms, true)}</dd></>}
                </dl>
                <Brief gid={id} />
                <CardCustomer id={id} />
              </div>}
              {i.action === 'reply' && on && (() => { const r = rOf(id); const snd = sendRow(i); return <div className="stack rv-reply" style={{ gap: 6 }}>
                <div className="row" style={{ gap: 12, fontSize: 13 }} role="radiogroup" aria-label="Reply to">
                  <label className="row" style={{ gap: 4 }}><input type="radio" name={'rall' + id} checked={!r.all} onChange={() => setR(id, { all: false })} /> Reply</label>
                  <label className="row" style={{ gap: 4 }}><input type="radio" name={'rall' + id} checked={!!r.all} onChange={() => setR(id, { all: true })} /> Reply all</label>
                  {!r.people && <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => setR(id, { people: true })}>＋ Add people{(r.to?.length || 0) + (r.cc?.length || 0) ? ` (${(r.to?.length || 0) + (r.cc?.length || 0)})` : ''}</button>}
                </div>
                {r.people && <>
                  <div className="recip-row"><label className="lbl" htmlFor={'rto' + id}>Add To</label>
                    <RecipientInput id={'rto' + id} value={r.to || []} onChange={(v) => setR(id, { to: v })} exclude={r.cc || []} placeholder="Name, email or @…" /></div>
                  <div className="recip-row"><label className="lbl" htmlFor={'rcc' + id}>Add Cc</label>
                    <RecipientInput id={'rcc' + id} value={r.cc || []} onChange={(v) => setR(id, { cc: v })} exclude={r.to || []} placeholder="Name, email or @…" /></div></>}
                <label className="lbl" htmlFor={'ins' + id}>Instructions for the reply (optional)</label>
                <input id={'ins' + id} className="inp" placeholder="e.g. propose Tuesday 10am ET, keep it short" value={instr[id] || ''} onChange={(e) => setInstr({ ...instr, [id]: e.target.value })} />
                {status?.gmail_can_send && <label className="row" style={{ gap: 6, fontSize: 13 }}><input type="checkbox" checked={snd} onChange={(e) => setR(id, { send: e.target.checked })} aria-label={'Send it: ' + (sm.topic || i.subject)} /> Send it (instead of a Gmail draft)</label>}
                <div className="meta">{snd ? 'The AI writes the reply when you click Review actions. You check it, choose whether it goes to 0. Handled, and click Send now.' :'The AI writes the draft when you click Review actions. You can edit it before it is saved in Gmail, and you send it yourself.'} Or <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => { setExp({ ...exp, [id]: true }); setReply({ ...reply, [id]: true }) }}>write it here</button></div>
              </div> })()}
              {ex && <div className="row" style={{ gap: 16 }}>
                <button className={reply[id] ? 'btn2 small' : 'btn small'} aria-expanded={!!reply[id]} onClick={() => setReply({ ...reply, [id]: !reply[id] })}>{reply[id] ? 'Close reply' : 'Reply'}</button>
                {!reply[id] && <button className="btn2 small" onClick={() => setReply({ ...reply, [id]: 'fwd' })}>Forward</button>}
                <button className="lnk" onClick={() => setOpen({ ...open, [id]: !open[id] })}>{open[id] ? 'Hide email' : 'Show email'}</button>
                <button className="lnk" onClick={() => go('/thread/' + id)}>Thread and context</button>
                <a className="lnk" href={gmailLink(status?.email, id)} target="_blank" rel="noopener" style={{ textDecoration: 'none' }}>Open in Gmail</a>
                <TaskLink item={i} onMade={(t) => setMade((m) => ({ ...m, [id]: t }))} />
                <RemindLink item={i} title={sm.topic || i.subject || 'Reminder'} />
                <TeachButton subject={i.subject} gmailThreadId={id} />
                <button className="lnk" aria-expanded={!!rule[id]} onClick={() => setRule({ ...rule, [id]: !rule[id] })}>＋ Rule</button>
                <PlanOnHome gid={id} />
              </div>}
              {ex && <CardFiles item={i} />}
              {ex && rule[id] && <RulePanel item={i} onClose={() => setRule({ ...rule, [id]: false })} onSaved={refresh} />}
              {ex && reply[id] && <ReplyPanel gid={id} status={status} start={reply[id] === 'fwd' ? 'fwd' : 'reply'} onMoved={(m) => sentAndMoved(id, m)} />}
              {ex && <HandlePanel item={i} opts={opts} onSave={(b) => saveHandling(i, b)} />}
              {ex && open[id] && <div className="stack" style={{ gap: 6 }}><EmailView /><EmailBody id={i.eligible_message_id}><div className="body"><PlainText text={i.body} /></div></EmailBody></div>}
            </div>
          </div>
        </div>
      })}
    {picked.length > 0 && <div className="bulk">
      <b>{picked.length} selected</b><span style={{ flex: 1 }} />
      <button className="btn2" style={{ minHeight: 34, color: '#1A1631' }} onClick={() => setSel({})}>Clear</button>
      <button className="btn" disabled={busy} onClick={doPreview}>{busy ? 'Preparing…' : `Review ${picked.length} actions`}</button>
    </div>}
    {preview && <div className="overlay" role="dialog" aria-modal="true" aria-label="Review actions">
      <div className="modal">
        <div className="between"><h2 className="h2" style={{ fontSize: 17 }}>Check before anything changes</h2><button className="btn2" onClick={() => setPreview(null)}>Close</button></div>
        <div className="meta">Checked against Gmail just now. If a conversation changes before you approve, it is skipped. {sends.length ? 'Emails marked Send go out only when you click Send now on each one; Approve and run never sends.' : 'Nothing is ever sent.'}</div>
        {sends.map(([id, s]) => <div key={'send' + id} className="card" style={{ padding: '10px 12px' }}>
          <div className="between" style={{ alignItems: 'center' }}><b><Star id={id} />{s.subject}</b><span className="tag warn">{s.move ? 'Send + Handled' : 'Send'}</span></div>
          {s.out && <div className="meta" style={{ marginTop: 4, overflowWrap: 'anywhere' }}><b>To:</b> <Addrs emails={s.out.to} />{s.out.cc.length ? <> · <b>Cc:</b> <Addrs emails={s.out.cc} /></> : null}</div>}
          {s.out?.goes_elsewhere && <div className="warnbox">{s.out.sender} asked for replies at another address: {s.out.reply_to}.</div>}
          {s.out?.sender_left_out && <div className="warnbox">{s.out.sender}, who wrote the email you answer, will not get this.</div>}
          {s.state !== 'sent' && s.out && <>
            <textarea className="ta" dir="auto" aria-label={'Email text for ' + s.subject} value={s.text} disabled={s.state === 'sending'} onChange={(e) => setSend(id, { text: e.target.value })}
              style={{ marginTop: 6, lineHeight: 1.55, resize: 'vertical', maxHeight: '55vh' }} rows={Math.min(24, Math.max(8, s.text.split('\n').length + 2))} />
            <label className="row" style={{ gap: 6, fontSize: 13 }}><input type="checkbox" checked={!!s.move} disabled={s.state === 'sending'} aria-label={'Move to Handled after sending: ' + s.subject}
              onChange={(e) => { keep(MOVE_KEY, e.target.checked ? '1' : '0'); setSend(id, { move: e.target.checked }) }} /> Move to 0. Handled after sending</label>
            <div className="meta">The earlier emails are quoted under your text. {!s.move ? 'The conversation stays in the Inbox.' : s.inbox.length ? (canMoveHandled(status) ? `After it is sent, ${s.inbox.length === 1 ? 'the Inbox email goes' : `all ${s.inbox.length} Inbox emails go`} to 0. Handled.` : 'Move to Handled needs Allow Gmail changes and the ALLOW switch (Settings).') : ''} It can’t be taken back.</div>
            <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn" disabled={s.state === 'sending' || !s.text.trim()} onClick={() => sendOne(id)}>{s.state === 'sending' ? 'Sending…' : 'Send now'}</button></div></>}
          {s.ok && <div className="ok">{s.ok}</div>}{s.error && <div className="err">{s.error}</div>}
        </div>)}
        {preview.items.map((p) => <div key={p.gmail_thread_id} className="card" style={{ padding: '10px 12px' }}>
          <div className="between" style={{ alignItems: 'center' }}><b><Star id={p.gmail_thread_id} />{p.subject}</b><span className={'tag' + (p.writes_gmail ? ' warn' : '')}>{p.action_label}</span></div>
          <div className="meta" style={{ marginTop: 4, wordBreak: 'break-all' }}>{p.description}</div>
          {p.action === 'reply' && <textarea className="ta" dir="auto" aria-label={'Draft text for ' + p.subject} value={preview.bodies[p.gmail_thread_id] ?? ''} disabled={busy}
            onChange={(e) => editDraft(p.gmail_thread_id, e.target.value)} style={{ marginTop: 6, lineHeight: 1.55, resize: 'vertical', maxHeight: '55vh' }}
            rows={Math.min(24, Math.max(8, (preview.bodies[p.gmail_thread_id] ?? '').split('\n').length + 2))} />}
          {p.action === 'reply' && <div className="meta">You can edit the draft here. What you see is what is saved in Gmail.</div>}</div>)}
        {emptyDraft && <div className="warnbox">A draft is empty. Write something, or go Back and untick it.</div>}
        {status?.mode === 'live' && !status.live_writes_allowed && <div className="warnbox">Live Gmail changes are off. Rows that change Gmail will be refused. Turn them on in Settings.</div>}
        <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn2" onClick={() => setPreview(null)}>{sends.length && sends.every(([, s]) => s.state === 'sent') && !preview.items.length ? 'Done' : 'Back'}</button>
          {preview.items.length > 0 && <button className="btn" disabled={busy || emptyDraft} onClick={doRun}>Approve and run</button>}</div>
      </div>
    </div>}
  </div>
}

function Suggestion({ s, onApply }) {
  const [st, setSt] = useState(null)
  if (st === 'no') return null
  return <div className="sugg">
    <span><b>Looks like {s.name}</b>{s.priority ? ' · ' + s.priority : ''}{s.owners ? ' · ' + s.owners : ''}{s.topic_title || s.topic_key ? ' · topic ' + (s.topic_title || s.topic_key) : ''}
      {s.uses > 0 && <span className="meta"> · you used it {s.uses}×</span>}</span>
    <span style={{ flex: 1 }} />
    <button className="btn" style={{ minHeight: 30 }} disabled={st === 'busy'} onClick={async () => { setSt('busy'); try { await onApply(); setSt('done') } catch { setSt(null) } }}>Apply</button>
    <button className="lnk" onClick={() => setSt('no')}>Not this</button>
  </div>
}

const tagOf = (subject) => ((subject || '').match(/\[([^\]]{3,40})\]/) || [])[1] || ''
const domOf = (email) => (email || '').split('@')[1]?.toLowerCase() || ''

// The customer summary of the conversation's (first) customer, under the conversation summary (R168)
function CardCustomer({ id }) {
  const c = useThreadCustomers(id)?.[0]
  return c ? <CustomerBrief oid={c.id} name={c.name} compact /> : null
}

// Handle: priority, who does it, what kind of work, which topic — and remember it for similar emails
function HandlePanel({ item, opts, onSave }) {
  const h = item.handling || {}; const sg = item.suggested || {}
  const [prio, setPrio] = useState(h.priority || item.priority)
  const [type, setType] = useState(h.work_type || sg.name || '')
  const [owners, setOwners] = useState(h.owners || sg.owners || '')
  const [topic, setTopic] = useState(sg.topic_title || '')
  const [remember, setRemember] = useState(true)
  const [dom, setDom] = useState(domOf(item.from_email)); const [words, setWords] = useState(tagOf(item.subject))
  const [msg, setMsg] = useState(null); const [busy, setBusy] = useState(false)
  const known = (opts?.work_types || []).find((w) => w.name.toLowerCase() === type.trim().toLowerCase())
  function pickType(v) {
    setType(v)
    const w = (opts?.work_types || []).find((x) => x.name.toLowerCase() === v.trim().toLowerCase())
    if (!w) return
    if (w.owners) setOwners(w.owners)
    if (w.priority) setPrio(w.priority)
    if (w.topic_title || w.topic_key) setTopic(w.topic_title || w.topic_key)
    if (w.match_domain) setDom(w.match_domain)
    if (w.match_words) setWords(w.match_words)
  }
  async function save(p = prio) {
    setBusy(true); setMsg(null)
    try {
      const r = await onSave({ priority: p, owners, work_type: type, topic, remember: remember && !!type.trim(), match_domain: dom, match_words: words, action: item.action })
      setMsg('Saved.' + (r.task_id ? ' Task assigned.' : '') + (r.remembered ? ` Next email like this will suggest ${type.trim()}.` : ''))
    } catch (e) { setMsg(e.message) } finally { setBusy(false) }
  }
  return <div className="handle">
    <div className="row" style={{ gap: 8, alignItems: 'center' }}><b>Priority</b>
      <div className="pills" role="group" aria-label="Priority">{['P1', 'P2', 'P3'].map((p) =>
        <button key={p} className={'pill' + (prio === p ? ' on' : '')} disabled={busy} onClick={() => { setPrio(p); save(p) }}>{p === 'P1' ? '⚑ P1 High' : p === 'P2' ? 'P2' : 'P3 Low'}</button>)}</div></div>
    <div className="hgrid">
      <label className="lbl">Kind of work<input className="inp" list="wt-list" placeholder="e.g. GE maintenance" value={type} onChange={(e) => pickType(e.target.value)} /></label>
      <label className="lbl">Assign to<input className="inp" list="people-list" placeholder="e.g. Nancy, Nikunj" value={owners} onChange={(e) => setOwners(e.target.value)} /></label>
      <label className="lbl">Topic<input className="inp" list="topic-list" placeholder="e.g. GE" value={topic} onChange={(e) => setTopic(e.target.value)} /></label>
    </div>
    <datalist id="wt-list">{(opts?.work_types || []).map((w) => <option key={w.id} value={w.name} />)}</datalist>
    <datalist id="people-list">{(opts?.people || []).map((p) => <option key={p} value={p} />)}</datalist>
    <datalist id="topic-list">{(opts?.topics || []).map((t) => <option key={t.key} value={t.title} />)}</datalist>
    {type.trim() && <div className="stack" style={{ gap: 6 }}>
      <label className="row" style={{ gap: 6, alignItems: 'center' }}><input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />
        {known ? <>Update <b>{known.name}</b> with these settings</> : <>Remember <b>{type.trim()}</b> for similar emails</>}</label>
      {remember && <div className="row" style={{ gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
        <span className="meta">Similar = from</span><input className="inp" style={{ width: 190 }} aria-label="Sender domain" placeholder="any sender" value={dom} onChange={(e) => setDom(e.target.value)} />
        <span className="meta">with any of the words</span><input className="inp" style={{ width: 220 }} aria-label="Words" placeholder="any words (comma-separated)" value={words} onChange={(e) => setWords(e.target.value)} />
        <span className="meta">· next time suggests: {prio}{owners ? ', ' + owners : ''}{topic ? ', topic ' + topic : ''}, {actionLabel(item.action)}</span></div>}
    </div>}
    <div className="row" style={{ gap: 10, alignItems: 'center' }}>
      <button className="btn" disabled={busy} onClick={() => save()}>{busy ? 'Saving…' : 'Save'}</button>
      {msg && <span className="meta">{msg}</span>}</div>
  </div>
}

// ＋ Rule: "mail like this one → do this" in a few clicks. Saved as a plain rule in My assistant (free, after every scan,
// with Undo); a Gmail step is only the card's suggested action — you still approve it (R140).
const STEPS = [['', 'No change'], ['handled', 'Move to 0. Handled'], ['trash', 'Trash'], ['keep', 'Keep in Inbox'], ['reply', 'Draft reply']]
function RulePanel({ item, onClose, onSaved }) {
  const email = (item.from_email || '').toLowerCase(); const dom = domOf(email)
  const [from, setFrom] = useState(email ? 'email' : 'any')
  const [useSubj, setUseSubj] = useState(!email); const [subj, setSubj] = useState(tagOf(item.subject) || item.subject || '')
  const [prio, setPrio] = useState(''); const [step, setStep] = useState(item.disposition === item.action ? '' : item.action)
  const [owner, setOwner] = useState(''); const [task, setTask] = useState(false)
  const [topic, setTopic] = useState(''); const [topics, setTopics] = useState([])
  const [msg, setMsg] = useState(null); const [busy, setBusy] = useState(false)
  useEffect(() => { api('/topics').then((x) => setTopics([...x].sort((a, b) => a.title.localeCompare(b.title)))).catch(() => {}) }, [])
  useEffect(() => { if (!msg?.ok) return; const t = setTimeout(() => setMsg(null), 5000); return () => clearTimeout(t) }, [msg])
  const topicTitle = topics.find((t) => t.key === topic)?.title
  const s = subj.trim()
  const when = [from === 'email' && 'from ' + email, from === 'domain' && 'from anyone @' + dom, useSubj && s && `subject has “${s}”`].filter(Boolean)
  const does = [task ? 'make a task' + (prio ? ' ' + prio : '') : prio && 'set ' + prio, owner.trim() && 'assign to ' + owner.trim(),
    step && 'suggest ' + STEPS.find(([k]) => k === step)[1], topicTitle && `add to topic “${topicTitle}”`].filter(Boolean)
  async function save() {
    setBusy(true); setMsg(null)
    try {
      const r = await post('/assistant/rule', { from_email: from === 'email' ? email : '', from_domain: from === 'domain' ? dom : '',
        subject: useSubj ? s : '', priority: prio, owner: owner.trim(), task, review: step, topic })
      setMsg({ ok: `Saved: ${r.text}` + (r.run?.actions ? ` Done on ${r.run.actions} email${r.run.actions > 1 ? 's' : ''} already.` : '') })
      onSaved?.()
    } catch (e) { setMsg({ err: e.message }) } finally { setBusy(false) }
  }
  return <div className="handle" role="group" aria-label="New rule">
    <div className="between" style={{ alignItems: 'center' }}><b>New rule for mail like this</b>
      <button className="lnk" aria-label="Close" onClick={onClose}>×</button></div>
    <div className="row" style={{ gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
      <span className="lbl" style={{ margin: 0 }}>From</span>
      <select className="sel" aria-label="From" value={from} onChange={(e) => setFrom(e.target.value)}>
        {email && <option value="email">{email}</option>}
        {dom && <option value="domain">anyone @{dom}</option>}
        <option value="any">any sender</option></select></div>
    <label className="row" style={{ gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
      <input type="checkbox" checked={useSubj} onChange={(e) => setUseSubj(e.target.checked)} /><span>Subject contains</span>
      <input className="inp" style={{ flex: 1, minWidth: 200 }} aria-label="Subject contains" value={subj}
        onChange={(e) => { setSubj(e.target.value); setUseSubj(true) }} /></label>
    <div className="row" style={{ gap: 8, alignItems: 'center', flexWrap: 'wrap' }}><b>Then</b>
      <div className="pills" role="group" aria-label="Rule priority">{[['', 'No priority'], ['P1', '⚑ P1 High'], ['P2', 'P2'], ['P3', 'P3 Low']].map(([p, l]) =>
        <button key={p} className={'pill' + (prio === p ? ' on' : '')} onClick={() => setPrio(p)}>{l}</button>)}</div>
      <select className="sel" aria-label="Suggested action" value={step} onChange={(e) => setStep(e.target.value)}>
        {STEPS.map(([k, l]) => <option key={k} value={k}>{k ? 'Suggest: ' + l : 'Action: no change'}</option>)}</select></div>
    <div className="row" style={{ gap: 12, alignItems: 'center', flexWrap: 'wrap' }}>
      <input className="inp" style={{ width: 220 }} list="people-list" aria-label="Rule assign to" placeholder="Assign to (optional)" value={owner} onChange={(e) => setOwner(e.target.value)} />
      <label className="row" style={{ gap: 6, alignItems: 'center' }}><input type="checkbox" checked={task} onChange={(e) => setTask(e.target.checked)} />Make a task</label>
      {topics.length > 0 && <select className="sel" aria-label="Rule topic" value={topic} onChange={(e) => setTopic(e.target.value)}>
        <option value="">Topic: none</option>
        {topics.map((t) => <option key={t.key} value={t.key}>Add to topic: {t.icon ? t.icon + ' ' : ''}{t.title}</option>)}</select>}</div>
    <div className="meta">{when.length && does.length ? <>When: {when.join(' · ')} → {does.join(', ')}. Runs on new mail after every scan and on the last 14 days now. A Gmail step is only suggested; you still approve it. Change or undo in <a className="lnk" href="#/assistant" style={{ padding: 0 }}>My assistant</a>.</>
      : !when.length ? 'Pick From or Subject.' : 'Pick what to do.'}</div>
    <div className="row" style={{ gap: 10, alignItems: 'center' }}>
      <button className="btn" disabled={busy || !when.length || !does.length} onClick={save}>{busy ? 'Saving…' : 'Save rule'}</button>
      {msg && <span className={msg.err ? 'err' : 'meta'}>{msg.err || msg.ok}</span>}</div>
  </div>
}

function defaultDraft(i, instructions) {
  const first = (i.from || '').split(' ')[0]
  return `Hi ${first},\n\n${instructions ? '[' + instructions + ']\n\n' : ''}Best,\nZohar`
}

// Mark as task → "Open task ✓" (kept after a refresh: the Review load returns the conversation's task)
function TaskLink({ item, onMade }) {
  const [busy, setBusy] = useState(false)
  const task = item.task
  if (task?.id) return <button className="lnk" onClick={() => go('/tasks/' + task.id)} title={task.title}>
    Open task ✓{task.status !== 'Open' ? ' (' + task.status + ')' : ''}</button>
  return <button className="lnk" disabled={busy} onClick={async () => {
    setBusy(true)
    try {
      const title = item.next_action || 'Follow up: ' + item.subject
      const r = await post('/tasks', { title, gmail_thread_id: item.gmail_thread_id,
        source_message_id: item.eligible_message_id, priority: item.priority, dedup_key: 'review:' + item.gmail_thread_id })
      onMade({ id: r.id, status: 'Open', title })
    } finally { setBusy(false) }
  }}>{busy ? 'Saving…' : 'Mark as task'}</button>
}

// Topic filter (R179): one small chip per topic on the shown cards, most cards first. Click = hide / show its cards.
// Only the first few chips show until More; a hidden topic stays in view (crossed out) so it can be shown again.
const NO_TOPIC = '__none'
const TOPICS_FIRST = 6
function TopicFilter({ items, topicMap, off, setOff }) {
  const [more, setMore] = useState(false)
  const list = useMemo(() => {
    const m = new Map(); let none = 0
    for (const i of items) {
      const ts = topicMap[i.gmail_thread_id] || []
      if (!ts.length) none++
      for (const t of ts) { const e = m.get(t.key) || { ...t, n: 0 }; e.n++; m.set(t.key, e) }
    }
    const xs = [...m.values()].sort((a, b) => b.n - a.n || a.title.localeCompare(b.title))
    if (none && xs.length) xs.push({ key: NO_TOPIC, title: 'No topic', n: none })
    return xs
  }, [items, topicMap])
  if (!list.length) return null
  const flip = (k) => { const s = new Set(off); if (s.has(k)) s.delete(k); else s.add(k); setOff(s) }
  // Hidden chips always show; the rest up to TOPICS_FIRST until More
  const visible = more ? list : list.filter((t, n) => n < TOPICS_FIRST || off.has(t.key))
  const rest = list.length - visible.length
  const hidden = list.filter((t) => off.has(t.key)).length
  return <div className="topic-filter" role="group" aria-label="Show or hide topics">
    {visible.map((t) => {
      const on = !off.has(t.key)
      return <button key={t.key} className={'tf-chip ' + (t.key === NO_TOPIC ? 'tf-none' : 'tc' + (t.id % 8)) + (on ? '' : ' off')} aria-pressed={on}
        title={(on ? 'Hide ' : 'Show ') + t.title + ' (' + t.n + ')'} onClick={() => flip(t.key)}>
        {t.icon && <span aria-hidden="true">{t.icon} </span>}{t.title} <span className="tf-n">{t.n}</span></button>
    })}
    {rest > 0 && <button className="linkbtn" onClick={() => setMore(true)}>+{rest} more</button>}
    {more && list.length > TOPICS_FIRST && <button className="linkbtn" onClick={() => setMore(false)}>Less</button>}
    {hidden > 0 && <button className="linkbtn" onClick={() => setOff(new Set())}>Show all</button>}
    {hidden === 0 && list.length > 1 && <button className="linkbtn" title="Hide every topic, then click the ones you want" onClick={() => setOff(new Set(list.map((t) => t.key)))}>Hide all</button>}
    {list.length > 1 && <Hint id="review-topics">Click a <b>topic</b> to hide its cards, click again to show them. <b>Hide all</b>, then click one, to see only that topic.</Hint>}
  </div>
}

// ＋ next to a card's topics: add this conversation to a topic, or start a new one (the labels update at once)
// The kind of work, left out when a topic with the same name is already shown on the card (no "Kids School" twice).
function WorkTypeTag({ id, name }) {
  const topics = useThreadTopics(id)
  if (!name) return null
  const n = name.trim().toLowerCase()
  if ((topics || []).some((t) => (t.title || '').trim().toLowerCase() === n)) return null
  return <span className="tag" title="Kind of work">{name}</span>
}

// The Sales finder thinks this conversation is about selling (sales.py, R165): add it to the Sales topic, or say it is not.
function SalesAsk({ id, s }) {
  const [done, setDone] = useState(false); const [err, setErr] = useState('')
  const have = useThreadTopics(id)
  if (!s || done || (have || []).some((t) => t.title.trim().toLowerCase() === 'sales')) return null
  const why = 'Looks like sales: ' + (s.reasons || []).join(' ')
  const decide = (add) => post('/sales/' + id, { add }).then(() => setDone(true)).catch((e) => setErr(e.message))
  return <span className="sales-ask" title={err || why}>
    <button className="tag sales" aria-label="Add to Sales topic" onClick={() => decide(true)}>💼 Sales? Add</button>
    <button className="tag-add" aria-label="Not sales" title="Not sales: never suggested again" onClick={() => decide(false)}>✕</button>
  </span>
}

function AddTopicButton({ id, subject }) {
  const [open, setOpen] = useState(false)
  const have = useThreadTopics(id)
  return <>
    <button className="tag-add" title="Add to topic" aria-label="Add to topic" onClick={() => setOpen(true)}>＋</button>
    {open && <AddToTopic thread={id} subject={subject} current={(have || []).map((t) => t.key)} onClose={() => setOpen(false)} onDone={() => {}} />}
  </>
}
