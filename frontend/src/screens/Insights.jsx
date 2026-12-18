import React, { useEffect, useState } from 'react'
import Star from '../Star.jsx'
import { TopicTags } from '../TopicTag.jsx'
import { api, post, put, hours, fmtDate, starStyle } from '../lib.js'
import TaskTag from '../TaskTag.jsx'
import { useNav } from '../nav.jsx'
import { go, Hint, Loading, Prio } from '../App.jsx'
import { AddToTopic } from './Topics.jsx'
import { MentionArea } from '../Mention.jsx'

const TABS = [['overlooked', 'Overlooked'], ['waiting', 'Waiting on them'], ['long', 'Long or split'], ['people', 'People'], ['me', 'You'], ['noise', 'Noise']]
const live = (xs) => xs.filter((x) => x.mark?.status !== 'removed')
const gone = (xs) => xs.filter((x) => x.mark?.status === 'removed')

// Order: Priority = your P1/P2/P3 (Review → Handle) first, then VIP, then the list's own weight; or by last message date.
const SORTS = [['priority', 'Priority'], ['newest', 'Newest'], ['oldest', 'Oldest']]
const RANK = { P1: 0, P2: 1, P3: 2 }
const WEIGHT = { overlooked: (x) => x.score || 0, waiting: (x) => x.waiting_days || 0, long: (x) => x.messages || 0 }
export function order(xs, by, kind) {
  const w = WEIGHT[kind] || (() => 0)
  const cmp = { newest: (a, b) => (b.last_ms || 0) - (a.last_ms || 0), oldest: (a, b) => (a.last_ms || 0) - (b.last_ms || 0),
    priority: (a, b) => (RANK[a.priority] ?? 3) - (RANK[b.priority] ?? 3) || (b.vip ? 1 : 0) - (a.vip ? 1 : 0) || w(b) - w(a) }[by] || (() => 0)
  return [...xs].sort(cmp)
}
const storedSort = () => { try { const v = localStorage.getItem('om-insights-sort'); return SORTS.some(([k]) => k === v) ? v : 'priority' } catch { return 'priority' } }

export default function Insights({ q }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const [tab, setTab] = useNav('tab', q.get('tab') || 'overlooked')
  const [topicFor, setTopicFor] = useState(null); const [flash, setFlash] = useState(null)
  const [sort, setSortRaw] = useState(storedSort)
  const setSort = (v) => { try { localStorage.setItem('om-insights-sort', v) } catch {} setSortRaw(v) }
  const load = () => api('/insights').then(setD).catch(setErr)
  useEffect(() => { load() }, [])
  if (!d) return <Loading err={err} />

  // Update one item's mark in every list it appears in (no reload, keeps scroll position).
  const setMark = (kind, thread, mark) => setD((x) => {
    const lists = { overlooked: ['overlooked', 'overlooked_handled'], waiting: ['waiting_on_them', 'waiting_handled'], long: ['long_threads'] }[kind]
    const y = { ...x }
    for (const n of lists) y[n] = y[n].map((i) => (i.thread === thread ? { ...i, mark } : i))
    return y
  })
  // A task belongs to the conversation, so every card of it gets the tick.
  const setTask = (thread, task) => setD((x) => {
    const y = { ...x }
    for (const n of ['overlooked', 'overlooked_handled', 'waiting_on_them', 'waiting_handled', 'long_threads']) y[n] = y[n].map((i) => (i.thread === thread ? { ...i, task } : i))
    return y
  })
  const P = { setTask, setMark, onTopic: setTopicFor, onFlash: setFlash, onReload: load }
  const T = (n) => ({ overlooked: live(d.overlooked).length, waiting: live(d.waiting_on_them).length, long: live(d.long_threads).length + d.fragmented.length, people: d.people.length })[n]

  return <div className="stack">
    <div><h1 className="h1">Insights · {d.window[0].slice(0, 4)}</h1><div className="meta">{d.threads_analyzed} real conversations. Junk and repeats are left out.</div></div>
    <div className="pills" role="tablist">{TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={'pill' + (tab === k ? ' on' : '')} onClick={() => setTab(k)}>{l}{T(k) != null ? ' · ' + T(k) : ''}</button>)}</div>
    {flash && <div className="ok">{flash}</div>}
    {['overlooked', 'waiting', 'long'].includes(tab) && <div className="row" role="group" aria-label="Order" style={{ alignItems: 'center' }}>
      <span className="meta">Order by</span>
      {SORTS.map(([k, l]) => <button key={k} className={'pill' + (sort === k ? ' on' : '')} aria-pressed={sort === k} onClick={() => setSort(k)}>{l}</button>)}
    </div>}

    {tab === 'overlooked' && <>
      <Hint id="ins-over">Requests from outside that <b>nobody on our side answered</b>. Change the order with <b>Order by</b>. Mail you moved to <b>0. Handled</b> is left out. <b>Move to Handled</b> closes it in Gmail (after you approve); <b>Remove</b> only hides it here.</Hint>
      {live(d.overlooked).length === 0 ? <div className="empty">Nothing overlooked. Well done.</div> : order(live(d.overlooked), sort, 'overlooked').map((o) => <Card key={o.thread} kind="overlooked" it={o} {...P}
        right={<>{o.priority && <Prio p={o.priority} knot={o.subject} />}{o.vip && <span className="tag warn">VIP</span>}<span className="tag">{o.waiting_days} days</span></>}
        meta={<>{o.from} · {o.org || '—'} ({o.kind}) · {o.pings > 1 ? o.pings + ' pings · ' : ''}{o.state}</>}
        signals={o.signals} sender={o.from_email} canHandle />)}
      <More title="Moved to Handled without a written reply" items={order(d.overlooked_handled, sort, 'overlooked')} kind="overlooked" P={P}
        meta={(o) => <>{o.from} · {o.org || '—'} · last {fmtDate(o.last_ms)}</>} />
      <More title="Removed" items={order(gone(d.overlooked), sort, 'overlooked')} kind="overlooked" P={P} meta={(o) => <>{o.from} · {o.org || '—'}</>} />
    </>}

    {tab === 'waiting' && <>
      <Hint id="ins-wait">Emails <b>you</b> sent with a question or request that got no answer. Nudge, call, or close them.</Hint>
      {live(d.waiting_on_them).length === 0 ? <div className="empty">Nobody owes you an answer.</div> : order(live(d.waiting_on_them), sort, 'waiting').map((w) => <Card key={w.thread} kind="waiting" it={w} {...P}
        right={<>{w.priority && <Prio p={w.priority} knot={w.subject} />}{w.vip && <span className="tag warn">VIP</span>}<span className="tag">{w.waiting_days} days</span></>}
        meta={<>To {w.to} · {w.org || '—'}{w.my_emails_in_a_row > 1 ? ` · you wrote ${w.my_emails_in_a_row} times in a row` : ''}</>} />)}
      <More title="Moved to Handled" items={order(d.waiting_handled, sort, 'waiting')} kind="waiting" P={P} meta={(w) => <>To {w.to} · {w.org || '—'}</>} />
      <More title="Removed" items={order(gone(d.waiting_on_them), sort, 'waiting')} kind="waiting" P={P} meta={(w) => <>To {w.to}</>} />
    </>}

    {tab === 'long' && <>
      <Hint id="ins-long">Conversations with <b>too many messages</b> (15+ or 10+ back-and-forths), and topics <b>split across several threads</b>. A call or one summary email usually ends them.</Hint>
      {order(live(d.long_threads), sort, 'long').map((t) => <Card key={t.thread} kind="long" it={t} {...P} noAsk right={<>{t.priority && <Prio p={t.priority} knot={t.subject} />}{t.vip && <span className="tag warn">VIP</span>}</>}
        meta={<>{t.org || '—'} · {t.messages} messages · {t.turns} turns · {t.days} days · last {fmtDate(t.last_ms)} · {t.hint}</>} />)}
      {d.fragmented.map((f, n) => <div key={n} className="card"><b>{(f.ids || []).map((x) => <Star key={x} id={x} />)}{f.subject}</b><div className="meta">{f.org} · split across {f.threads} threads</div><div className="meta">{f.hint}</div></div>)}
      {live(d.long_threads).length + d.fragmented.length === 0 && <div className="empty">No overly long or split conversations.</div>}
      <More title="Removed" items={order(gone(d.long_threads), sort, 'long')} kind="long" P={P} meta={(t) => <>{t.org || '—'} · {t.messages} messages</>} />
    </>}

    {tab === 'people' && <>
      <Hint id="ins-people">How each person works with you: <b>their reply time</b>, <b>yours</b>, how often you must follow up, and when they are active.</Hint>
      <div className="tblwrap"><table className="tbl"><thead><tr><th>Person</th><th>Their reply</th><th>Your reply</th><th>Answers</th><th>Follow-ups</th><th>Tips</th></tr></thead><tbody>
        {d.people.map((p) => <tr key={p.id}><td><b style={{ fontWeight: 600 }}>{p.name}</b><div className="meta">{p.org || p.email} · {p.from_them}↓ {p.to_them}↑</div></td>
          <td>{hours(p.their_median_reply_h)}</td><td>{hours(p.my_median_reply_h)}</td><td>{p.answer_rate == null ? '—' : Math.round(p.answer_rate * 100) + '%'}</td>
          <td>{p.avg_follow_ups || 0}</td><td className="meta" style={{ minWidth: 220 }}>{p.tips.join(' ')}</td></tr>)}
      </tbody></table></div>
    </>}

    {tab === 'me' && <>
      <Hint id="ins-me">Your own habits from the mail you sent. Use the tips to answer faster and write clearer.</Hint>
      <div className="tiles">
        <Tile n={d.me.sent} l="Emails you sent" /><Tile n={hours(d.me.median_reply_h)} l="Your median reply" />
        <Tile n={(d.me.same_day_pct ?? '—') + '%'} l="Answered same day" /><Tile n={d.me.after_hours_pct + '%'} l="Before 7:00 or after 21:00" />
        <Tile n={d.me.weekend_pct + '%'} l="On weekends" /><Tile n={d.me.avg_words} l="Average words" />
      </div>
      <div className="card"><p className="cap">Tips for you</p>{d.me.tips.length ? <ul>{d.me.tips.map((t) => <li key={t} className="txt">{t}</li>)}</ul> : <div className="empty">No issues found.</div>}</div>
      <div className="card"><p className="cap">Reply speed by kind of contact</p>{Object.entries(d.me.median_reply_h_by_kind).map(([k, v]) => <div key={k} className="item"><span>{k}</span><span>{hours(v)}</span></div>)}</div>
      {d.me.chasing.length > 0 && <div className="card"><p className="cap">Where you chased (3+ emails in a row)</p>{d.me.chasing.map((c) => <div key={c.thread} className="item"><button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/thread/' + c.thread)}><Star id={c.thread} />{c.subject}</button><span className="meta">{c.follow_ups} follow-ups{c.still_waiting ? ' · still waiting' : ''}</span></div>)}</div>}
    </>}

    {tab === 'noise' && <>
      <Hint id="ins-noise">What the scan <b>left out</b>. If something here matters, add a <b>keep</b> rule in the Playbook.</Hint>
      <div className="tiles">{Object.entries(d.excluded).map(([k, v]) => <Tile key={k} n={v} l={{ promo: 'Promotions', bulk: 'Mailing lists', auto: 'Automatic', repeat_older: 'Older repeats', rule_junk: 'Your junk rules' }[k] || k} />)}</div>
      <div className="card"><p className="cap">Noisiest senders</p>{d.noisiest_senders.map((s) => <div key={s.sender} className="item"><span style={{ wordBreak: 'break-all' }}>{s.sender}</span><span className="meta">{s.threads} · {s.reason}</span></div>)}
        <button className="lnk" onClick={() => go('/playbook')}>Manage sender rules</button></div>
    </>}

    {topicFor && <AddToTopic thread={topicFor.thread} subject={topicFor.subject} onClose={() => setTopicFor(null)}
      onDone={(t) => { setTopicFor(null); setFlash(<>Added to <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/topic/' + t.key)}>{t.title}</button>.</>) }} />}
  </div>
}

export const StarTag = ({ label }) => {
  const s = starStyle(label)
  return <span className="tag glabel" title={'Gmail: ' + label}><span className={'star-ico' + (s.icon === '★' ? ' is-star' : '')} style={{ '--sc': s.color }}>{s.icon}</span> {label}</span>
}
// Gmail labels as tags. The star is not one of them: the star icon next to the subject shows it (and changes it).
export const Labels = ({ labels }) => { const ls = (labels || []).filter((l) => !starStyle(l)); return ls.length ? <span className="row" style={{ gap: 4, flexWrap: 'wrap' }}>{ls.map((l) => <span key={l} className="tag glabel">{l}</span>)}</span> : null }

// One insight card: subject, Gmail labels, the ask, a comment, and the actions (comment, remove/restore, topic, task, mute).
function Card({ kind, it, meta, right, signals, sender, noAsk, canHandle, setTask, setMark, onTopic, onFlash, onReload }) {
  const [editing, setEditing] = useState(false); const [note, setNote] = useState(it.mark?.note || ''); const [busy, setBusy] = useState(false)
  const removed = it.mark?.status === 'removed'
  const [pv, setPv] = useState(null); const [herr, setHerr] = useState(null)
  // Move to 0. Handled: the same approval flow as Review (preview checked against Gmail -> Approve -> Guard), nothing before.
  async function previewHandled() {
    setBusy(true); setHerr(null)
    try { setPv(await post('/actions/preview', { items: [{ gmail_thread_id: it.thread, action: 'handled', eligible_message_id: null, close: true }] })) }
    catch (e) { setHerr(e.message) } finally { setBusy(false) }
  }
  async function runHandled() {
    setBusy(true); setHerr(null)
    try {
      const r = await post('/actions/execute', { batch_id: pv.batch_id, confirm_token: pv.confirm_token })
      const row = r.items?.[0]
      if (row?.result !== 'done') { setHerr(row?.result_detail || 'Not moved. Check it in Gmail.'); setPv(null); return }
      setPv(null); onFlash('Moved to 0. Handled: ' + it.subject); onReload?.()
    } catch (e) { setHerr(e.message); setPv(null) } finally { setBusy(false) }
  }
  async function mark(body) {
    setBusy(true)
    try { const m = await put('/insights/marks', { kind, thread: it.thread, ...body }); setMark(kind, it.thread, m) } finally { setBusy(false) }
  }
  async function makeTask() {
    const title = 'Follow up: ' + it.subject
    setBusy(true); setHerr(null)
    try {
      const r = await post('/tasks', { title, gmail_thread_id: it.thread, notes: it.mark?.note || null })
      setTask(it.thread, { id: r.id, status: 'Open', title })
      onFlash((r.updated ? 'Added to the open task: ' : 'Task created: ') + title)
    } catch (e) { setHerr(e.message) } finally { setBusy(false) }
  }
  return <div className={'card' + (removed ? ' removed' : '')}>
    <div className="between" style={{ alignItems: 'center' }}><span><Star id={it.thread} toggle /><button className="subj" onClick={() => go('/thread/' + it.thread)}>{it.subject}</button></span>
      <span className="row wt-side"><TopicTags id={it.thread} /><TaskTag task={it.task} onChange={(t) => setTask(it.thread, t)} />{right}</span></div>
    <div className="meta">{meta}</div>
    <div style={{ marginTop: 4 }}><Labels labels={it.labels} /></div>
    {!noAsk && it.ask && <div className="txt" style={{ marginTop: 6 }}>“{it.ask}”</div>}
    {signals?.length > 0 && <div className="row" style={{ marginTop: 6 }}>{signals.map((s) => <span key={s} className="tag warn">{s}</span>)}</div>}
    {it.mark?.note && !editing && <div className="note">{it.mark.note}</div>}
    {editing && <div className="stack" style={{ marginTop: 8, gap: 6 }}>
      <label className="sr" htmlFor={'n-' + it.thread}>Comment</label>
      <MentionArea id={'n-' + it.thread} className="ta" rows={3} autoFocus placeholder="What happened, what to do next… (@ to add a person)" value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="row"><button className="btn" disabled={busy} onClick={() => mark({ note }).then(() => setEditing(false))}>Save comment</button><button className="btn2" onClick={() => setEditing(false)}>Cancel</button></div>
    </div>}
    {pv && <div className="stack" style={{ marginTop: 8, gap: 6 }}>
      <div className="meta" style={{ wordBreak: 'break-all' }}>{pv.items[0]?.targets?.length ? pv.items[0].description : 'Nothing to move: the newest email is already handled, or is yours. Scan now to update this list.'}</div>
      <div className="row">{pv.items[0]?.targets?.length > 0 && <button className="btn" disabled={busy} onClick={runHandled}>Approve and move</button>}
        <button className="btn2" onClick={() => setPv(null)}>Cancel</button></div>
    </div>}
    {herr && <div className="warnbox" style={{ marginTop: 8 }}>{herr}</div>}
    <div className="acts">
      {canHandle && !removed && !it.handled && <button className="lnk" disabled={busy} onClick={previewHandled}>Move to Handled</button>}
      <button className="lnk" onClick={() => setEditing(!editing)}>{it.mark?.note ? 'Edit comment' : 'Comment'}</button>
      {removed ? <button className="lnk" disabled={busy} onClick={() => mark({ status: 'open' })}>Restore</button>
        : <button className="lnk" disabled={busy} onClick={() => mark({ status: 'removed' })}>Remove</button>}
      <button className="lnk" onClick={() => onTopic({ thread: it.thread, subject: it.subject })}>Add to topic</button>
      {it.task?.id ? <button className="lnk" title={it.task.title} onClick={() => go('/tasks/' + it.task.id)}>Open task ✓{it.task.status !== 'Open' ? ' (' + it.task.status + ')' : ''}</button>
        : <button className="lnk" disabled={busy} onClick={makeTask}>Make a task</button>}
      {sender && <button className="lnk" title={'Junk rule for ' + sender} onClick={() => post('/playbook/rules', { match_type: 'email', pattern: sender, treatment: 'junk', note: 'Muted from Insights' })
        .then(() => mark({ status: 'removed' })).then(() => onFlash(`Muted ${sender}. Their mail is junk from the next scan on (Playbook → Sender rules to undo).`))}>Mute sender</button>}
    </div>
  </div>
}

function More({ title, items, kind, P, meta }) {
  const [open, setOpen] = useState(false)
  if (!items?.length) return null
  return <div>
    <button className="lnk" onClick={() => setOpen(!open)}>{open ? '▾' : '▸'} {title} · {items.length}</button>
    {open && <div className="stack">{items.map((o) => <Card key={o.thread} kind={kind} it={o} {...P} meta={meta(o)} />)}</div>}
  </div>
}

const Tile = ({ n, l }) => <div className="tile" style={{ cursor: 'default' }}><span className="num">{n}</span><span className="meta">{l}</span></div>
