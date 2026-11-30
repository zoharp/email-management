import React, { useEffect, useMemo, useRef, useState } from 'react'
import Star from '../Star.jsx'
import { api, post, ACTIONS, actionLabel, fmtDate, fmtAgo, gmailLink } from '../lib.js'
import { useNav } from '../nav.jsx'
import { go, Hint, Loading, Prio } from '../App.jsx'
import { PlanOnHome } from './Home.jsx'
import { TeachButton } from './Teach.jsx'
import { Brief } from './Brief.jsx'
import { KIND, RemindLink, when } from './ComingUp.jsx'
import { StarTag } from './Insights.jsx'
import { ChargeTag } from '../ChargeTag.jsx'

const RANGES = [['today', 'Today'], ['7d', 'Last 7 days'], ['30d', 'Last 30 days'], ['90d', 'Last 90 days'], ['backlog', 'All Inbox']]
const DAYS = { '7d': 7, '30d': 30, '90d': 90 }

// The last range and filter are remembered on this device (localStorage)
const stored = (key, ok, dflt) => { try { const v = localStorage.getItem(key); return ok(v) ? v : dflt } catch { return dflt } }
const keep = (key, v) => { try { localStorage.setItem(key, v) } catch {} }

export default function Review({ status }) {
  const [range, setRangeRaw] = useState(() => stored('om-review-range', (v) => RANGES.some(([k]) => k === v), 'today'))
  const setRange = (v) => { keep('om-review-range', v); setRangeRaw(v) }
  const [data, setData] = useState(null); const [err, setErr] = useState(null)
  const [choice, setChoice] = useNav('choice', {}); const [sel, setSel] = useNav('sel', {}); const [open, setOpen] = useNav('open', {}); const [exp, setExp] = useNav('exp', {}); const [ai, setAi] = useState({})
  const [instr, setInstr] = useNav('instr', {}); const [filter, setFilterRaw] = useState(() => stored('om-review-filter', (v) => !!v, 'all'))
  const setFilter = (v) => { keep('om-review-filter', v); setFilterRaw(v) }
  const [opts, setOpts] = useState(null); const [hand, setHand] = useState({}); const [made, setMade] = useState({})
  const [preview, setPreview] = useState(null); const [result, setResult] = useState(null); const [busy, setBusy] = useState(false)
  const [edits, setEdits] = useNav('edits', {})   // drafts you changed in the check box: kept until saved in Gmail

  const first = useRef(true)   // Back brings the ticks and choices along; a range change or a run clears them
  const load = () => {
    setData(null); setErr(null)
    let path = '/review'
    if (range === 'backlog') path += '?scope=backlog'
    if (DAYS[range] && status) {
      const end = new Date(status.today + 'T12:00:00'); const start = new Date(end); start.setDate(end.getDate() - (DAYS[range] - 1))
      path += `?start=${start.toISOString().slice(0, 10)}&end=${status.today}`
    }
    if (range === 'today' && status) path += `?date=${status.today}`
    api(path).then((d) => { setData(d); if (first.current) first.current = false; else { setChoice({}); setSel({}) } }).catch(setErr)
  }
  useEffect(() => { if (status) load() }, [range, status?.today])
  const loadOpts = () => api('/handling/options').then(setOpts).catch(() => {})
  useEffect(() => { loadOpts() }, [])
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
    const ids = data.items.filter((i) => i.engine === 'plain' && !ai[i.gmail_thread_id]).map((i) => i.gmail_thread_id).slice(0, 60)
    if (!ids.length) return
    let live = true
    post('/review/summaries', { gmail_thread_ids: ids }).then((r) => { if (live) setAi((a) => ({ ...a, ...r.items })) }).catch(() => {})
    return () => { live = false }
  }, [data])

  const items = useMemo(() => (data?.items || []).map((i) => {
    const h = hand[i.gmail_thread_id]
    const x = h ? { ...i, handling: h, suggested: null, priority: h.priority || i.priority, owner: h.owners || i.owner } : i
    const task = made[i.gmail_thread_id] || x.task
    // A task or your own handling means it matters: a Trash suggestion becomes Keep in Inbox (your own pick still wins)
    const disposition = x.disposition === 'trash' && (task?.id || x.handling) ? 'keep' : x.disposition
    return { ...x, task, disposition, action: choice[i.gmail_thread_id] || disposition }
  }), [data, choice, hand, made])
  const counts = useMemo(() => items.reduce((c, i) => ({ ...c, [i.action]: (c[i.action] || 0) + 1 }), {}), [items])
  // A remembered filter with nothing in this range shows All (its pill is hidden), and comes back when it has rows again
  const f = filter !== 'all' && counts[filter] ? filter : 'all'
  const shown = f === 'all' ? items : items.filter((i) => i.action === f)
  const picked = items.filter((i) => sel[i.gmail_thread_id])

  async function doPreview() {
    setBusy(true); setResult(null)
    try {
      // Reply rows: the AI writes each draft from your instruction (same as the conversation page); template only without a key
      const bodies = {}
      await Promise.all(picked.filter((i) => i.action === 'reply').map(async (i) => {
        const id = i.gmail_thread_id; const e = edits[id]
        if (e && e.msg === i.eligible_message_id && e.instr === (instr[id] || '')) { bodies[id] = e.body; return }
        try {
          const r = await post('/drafts/write', { gmail_thread_id: id, instruction: (instr[id] || '').trim() || 'Answer what they asked.' })
          bodies[id] = r.body
        } catch { bodies[id] = defaultDraft(i, instr[id]) }
      }))
      const p = await post('/actions/preview', { items: picked.map((i) => ({
        gmail_thread_id: i.gmail_thread_id, action: i.action, eligible_message_id: i.eligible_message_id,
        draft_body: i.action === 'reply' ? bodies[i.gmail_thread_id] : undefined,
        task: i.action === 'follow' ? { title: i.next_action || 'Follow up: ' + i.subject, priority: i.priority } : undefined,
      })) })
      setPreview({ ...p, bodies, shown: { ...bodies } })
    } catch (e) { setResult({ error: e.message }) } finally { setBusy(false) }
  }
  // Keep latest only: in every shown conversation the newest stays, all older Inbox emails go to Handled (no ticking).
  // Same check box and approval; the suggested action of each card is not touched. Trash / Handled rows have their own step.
  const long = shown.filter((i) => i.older_inbox > 0 && !['trash', 'handled'].includes(i.action))
  const longOlder = long.reduce((n, i) => n + i.older_inbox, 0)
  async function tidy() {
    setBusy(true); setResult(null)
    try {
      const p = await post('/actions/preview', { items: long.map((i) => ({
        gmail_thread_id: i.gmail_thread_id, action: 'latest', eligible_message_id: i.eligible_message_id })) })
      setPreview({ ...p, bodies: {}, shown: {} })
    } catch (e) { setResult({ error: e.message }) } finally { setBusy(false) }
  }
  async function doRun() {
    setBusy(true)
    const changed = Object.fromEntries(Object.entries(preview.bodies).filter(([id, b]) => b !== preview.shown[id]))
    try {
      const r = await post('/actions/execute', { batch_id: preview.batch_id, confirm_token: preview.confirm_token, bodies: changed })
      const done = new Set(r.items.filter((x) => x.result === 'done' && x.action !== 'latest').map((x) => x.gmail_thread_id))
      setEdits((e) => Object.fromEntries(Object.entries(e).filter(([id]) => !done.has(id))))
      setResult(r); setPreview(null); load()
    }
    catch (e) { setResult({ error: e.message }); setPreview(null) } finally { setBusy(false) }
  }

  const editDraft = (id, body) => {
    const i = items.find((x) => x.gmail_thread_id === id)
    setPreview((p) => ({ ...p, bodies: { ...p.bodies, [id]: body } }))
    setEdits((e) => ({ ...e, [id]: { body, msg: i?.eligible_message_id, instr: instr[id] || '' } }))
  }
  const emptyDraft = !!preview && Object.values(preview.bodies || {}).some((b) => !b.trim())

  return <div className="stack">
    <div className="between">
      <div><h1 className="h1">Review</h1>
        <div className="meta">{status ? new Date(status.today + 'T12:00:00').toLocaleDateString('en-US', { weekday: 'long', month: 'short', day: 'numeric' }) : ''} · Inbox, not yet Handled · {items.length} conversations</div></div>
      <div className="pills" role="group" aria-label="Date range">{RANGES.map(([k, l]) => <button key={k} className={'pill' + (range === k ? ' on' : '')} onClick={() => setRange(k)}>{l}</button>)}</div>
    </div>
    <Hint id="review">One card per conversation: what it is about and what they want. Tap a card for details, check the <b>suggested action</b>, tick rows, then <b>Review actions</b>. Nothing changes in Gmail until you approve.</Hint>
    {data?.coverage === 'incomplete' && <div className="warnbox">The last sync did not finish. Some mail may be missing.</div>}
    {result?.error && <div className="err">{result.error}</div>}
    {result?.batch && <div className="ok">Done: {result.items.filter((i) => i.result === 'done').length} of {result.items.length}.
      {result.items.filter((i) => i.result !== 'done').map((i) => <div key={i.id}>{i.subject}: {i.result_detail || i.result}</div>)}
      {' '}<button className="lnk" onClick={() => go('/activity')}>Activity</button></div>}
    <div className="pills" role="group" aria-label="Filter by action">
      <button className={'pill' + (f === 'all' ? ' on' : '')} onClick={() => setFilter('all')}>All · {items.length}</button>
      {ACTIONS.filter(([k]) => counts[k]).map(([k, l]) => <button key={k} className={'pill' + (f === k ? ' on' : '')} onClick={() => setFilter(k)}>{l} · {counts[k]}</button>)}
    </div>
    {long.length > 0 && <div className="sugg">
      <span>{longOlder} older email{longOlder === 1 ? '' : 's'} in {long.length} conversation{long.length === 1 ? '' : 's'} still in your Inbox</span><span style={{ flex: 1 }} />
      <button className="btn" disabled={busy} title="The newest email of each conversation stays in the Inbox. The older ones go to 0. Handled, after you approve." onClick={tidy}>Keep latest only</button>
    </div>}
    {data && shown.length > 0 && (() => {
      const all = shown.every((i) => sel[i.gmail_thread_id]); const some = !all && shown.some((i) => sel[i.gmail_thread_id])
      const toggle = () => { const n = { ...sel }; shown.forEach((i) => { if (all) delete n[i.gmail_thread_id]; else n[i.gmail_thread_id] = true }); setSel(n) }
      return <label className="row" style={{ gap: 10, alignItems: 'center', padding: '0 14px', cursor: 'pointer' }}>
        <input type="checkbox" checked={all} ref={(el) => { if (el) el.indeterminate = some }} onChange={toggle} aria-label="Select all on this page" style={{ width: 20, height: 20 }} />
        <span className="meta">{all ? 'Unselect all' : 'Select all'} {shown.length}{f !== 'all' ? ' · ' + actionLabel(f) : ''}</span>
      </label>
    })()}
    {!data ? <Loading err={err} /> : shown.length === 0 ? <div className="empty">Nothing to review here. Inbox zero for this range.</div> :
      shown.map((i) => {
        const id = i.gmail_thread_id; const on = !!sel[id]
        const ex = !!exp[id]; const sm = ai[id] || i
        return <div key={id} className={'card' + (on ? ' sel' : '')}>
          <div className="row" style={{ alignItems: 'flex-start', flexWrap: 'nowrap' }}>
            <input type="checkbox" checked={on} onChange={() => setSel({ ...sel, [id]: !on })} aria-label={'Select ' + (sm.topic || i.subject)} style={{ width: 20, height: 20, marginTop: 2, flexShrink: 0 }} />
            <div style={{ flex: 1, minWidth: 0 }} className="stack" >
              <div className="rv-head">
                <button className="rv-sum" aria-expanded={ex} onClick={() => setExp({ ...exp, [id]: !ex })}>
                  <span className="rv-topic"><Prio p={i.priority} /> {sm.topic}
                    {i.handling?.work_type && <span className="tag">{i.handling.work_type}</span>}
                    {i.handling?.owners && <span className="tag ok">→ {i.handling.owners}</span>}
                    {i.task?.id && <span className="tag ok">Task ✓</span>}
                    {i.reminder && <span className="tag warn" title="In Tasks → Coming up">{(KIND[i.reminder.kind] || KIND.other)[0]} {when(i.reminder)}</span>}
                    {i.charge && <ChargeTag c={i.charge} />}
                    {i.star && <StarTag label={i.star} />}{i.unread && <span className="tag">Unread</span>}{i.vip && <span className="tag warn">VIP</span>}</span>
                  {sm.gist && <span className="rv-gist">{sm.gist}</span>}
                  <span className="meta">{i.from}{i.org ? ' · ' + i.org : ''} · {fmtDate(i.date_ms, true)} · {fmtAgo(i.date_ms)}{i.messages > 1 ? ' · ' + i.messages + ' msgs' : ''}{i.older_inbox > 0 ? ' · ' + (i.older_inbox + 1) + ' in Inbox' : ''}</span>
                </button>
                <div className="rv-act">
                  <select className="sel" value={i.action} aria-label="Action" onChange={(e) => setChoice({ ...choice, [id]: e.target.value })}>
                    {ACTIONS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
                  <button className="rv-chev" aria-label={ex ? 'Collapse' : 'Expand'} aria-expanded={ex} onClick={() => setExp({ ...exp, [id]: !ex })}>{ex ? '▴' : '▾'}</button>
                </div>
              </div>
              {i.suggested && <Suggestion s={i.suggested} onApply={() => saveHandling(i, {
                priority: i.suggested.priority, owners: i.suggested.owners, work_type: i.suggested.name, topic: i.suggested.topic_title || i.suggested.topic_key || '' })} />}
              {ex && <div className="rv-detail">
                <div className="row"><button className="subj" onClick={() => go('/thread/' + id)}>{i.subject || '(no subject)'}</button></div>
                <div className="meta">{i.from_email} · {i.org ? <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => go('/org/' + i.org_id)}>{i.org}</button> : '—'} · {fmtDate(i.date_ms, true)} · {i.messages} msg
                  {i.latest_activity && <> · latest: {i.latest_activity.direction === 'out' ? 'you' : i.latest_activity.from}</>}</div>
                <div className="txt">{i.summary}</div>
                {i.next_action && <div className="meta"><b style={{ color: '#1A1631' }}>Next:</b> {i.next_action}{i.owner ? <> · <b style={{ color: '#1A1631' }}>Owner:</b> {i.owner}</> : null}</div>}
                <div className="meta"><b style={{ color: '#1A1631' }}>Why:</b> {i.action === i.disposition ? i.reason : 'Your choice (suggested: ' + actionLabel(i.disposition) + ')'}</div>
                <Brief gid={id} />
              </div>}
              {i.action === 'reply' && on && <div>
                <label className="lbl" htmlFor={'ins' + id}>Instructions for the draft (optional)</label>
                <input id={'ins' + id} className="inp" placeholder="e.g. propose Tuesday 10am ET, keep it short" value={instr[id] || ''} onChange={(e) => setInstr({ ...instr, [id]: e.target.value })} />
                <div className="meta" style={{ marginTop: 4 }}>The AI writes the draft when you click Review actions. You can edit it before it is saved in Gmail, and you send it yourself. <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => go('/thread/' + id)}>Write it in full</button></div>
              </div>}
              {ex && <div className="row" style={{ gap: 16 }}>
                <button className="lnk" onClick={() => setOpen({ ...open, [id]: !open[id] })}>{open[id] ? 'Hide email' : 'Show email'}</button>
                <button className="lnk" onClick={() => go('/thread/' + id)}>Thread and context</button>
                <a className="lnk" href={gmailLink(status?.email, id)} target="_blank" rel="noopener" style={{ textDecoration: 'none' }}>Open in Gmail</a>
                <TaskLink item={i} onMade={(t) => setMade((m) => ({ ...m, [id]: t }))} />
                <RemindLink item={i} title={sm.topic || i.subject || 'Reminder'} />
                <TeachButton subject={i.subject} gmailThreadId={id} />
                <PlanOnHome gid={id} />
              </div>}
              {ex && <HandlePanel item={i} opts={opts} onSave={(b) => saveHandling(i, b)} />}
              {ex && open[id] && <div><div className="body">{i.body}</div><div className="meta" style={{ marginTop: 4 }}>Plain text only. Images and links are not loaded.</div></div>}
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
        <div className="meta">Checked against Gmail just now. If a conversation changes before you approve, it is skipped. Nothing is ever sent.</div>
        {preview.items.map((p) => <div key={p.gmail_thread_id} className="card" style={{ padding: '10px 12px' }}>
          <div className="between" style={{ alignItems: 'center' }}><b><Star id={p.gmail_thread_id} />{p.subject}</b><span className={'tag' + (p.writes_gmail ? ' warn' : '')}>{p.action_label}</span></div>
          <div className="meta" style={{ marginTop: 4, wordBreak: 'break-all' }}>{p.description}</div>
          {p.action === 'reply' && <textarea className="ta" aria-label={'Draft text for ' + p.subject} value={preview.bodies[p.gmail_thread_id] ?? ''} disabled={busy}
            onChange={(e) => editDraft(p.gmail_thread_id, e.target.value)} style={{ marginTop: 6, lineHeight: 1.55, resize: 'vertical', maxHeight: '55vh' }}
            rows={Math.min(24, Math.max(8, (preview.bodies[p.gmail_thread_id] ?? '').split('\n').length + 2))} />}
          {p.action === 'reply' && <div className="meta">You can edit the draft here. What you see is what is saved in Gmail.</div>}</div>)}
        {emptyDraft && <div className="warnbox">A draft is empty. Write something, or go Back and untick it.</div>}
        {status?.mode === 'live' && !status.live_writes_allowed && <div className="warnbox">Live Gmail changes are off. Rows that change Gmail will be refused. Turn them on in Settings.</div>}
        <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn2" onClick={() => setPreview(null)}>Back</button>
          <button className="btn" disabled={busy || emptyDraft} onClick={doRun}>Approve and run</button></div>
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
