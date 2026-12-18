import React, { useEffect, useRef, useState } from 'react'
import Star from '../Star.jsx'
import { api, post, put, del, md, fmtDate } from '../lib.js'
import { leaveTo, useNav, useTitle } from '../nav.jsx'
import { go, Hint, Loading, Prio } from '../App.jsx'
import { Labels } from './Insights.jsx'
import { CAT_LABEL } from '../labels.js'
import { createTopic } from '../topicJobs.js'
import { IconPicker, suggestIcons } from '../TopicIcon.jsx'
import { Rich, OpenItems, nameList } from '../Rich.jsx'
import { KeyFacts, KeepPin, keepFact, addFacts } from '../KeyFacts.jsx'
import { ThreadNote } from '../NoteTag.jsx'

const CATS = ['Business opportunity', 'Customer', 'Partner', 'Investor', 'Vendor', 'Legal', 'Personal', 'Other']

// [n] in Markdown -> link to the email it cites.
function cited(text, sources) {
  return md(text).replace(/\[(\d+)\]/g, (m, n) => {
    const s = sources.find((x) => x.n === +n)
    return s ? `<a href="#/thread/${s.gmail_thread_id}" title="${(s.subject || '').replace(/[<>"]/g, '')}">[${n}]</a>` : m
  })
}

// Category picker: the built-in ones, every category one of your topics uses, and "+ New category…".
// A category of your own has no table behind it: it is listed as long as a topic has it.
function CatSelect({ id, value, onChange, topics }) {
  const [adding, setAdding] = useState(false); const [name, setName] = useState('')
  const own = []
  for (const c of [value, ...(topics || []).map((t) => t.category)]) if (c && !CATS.includes(c) && !own.includes(c)) own.push(c)
  const all = [...CATS, ...own.sort((a, b) => a.localeCompare(b))]
  function add() {
    const n = name.trim().replace(/\s+/g, ' ')
    if (!n) return
    setAdding(false); setName('')
    // Same name in other capitals = the one already there.
    onChange(n.toLowerCase() === 'no category' ? '' : all.find((c) => c.toLowerCase() === n.toLowerCase()) || n)
  }
  if (adding) return <div className="row" style={{ flexWrap: 'wrap' }}>
    <input id={id} className="inp" style={{ width: 220 }} maxLength={40} placeholder="New category name" aria-label="New category name" autoFocus value={name} onChange={(e) => setName(e.target.value)}
      onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); add() } if (e.key === 'Escape') { e.stopPropagation(); setAdding(false) } }} />
    <button type="button" className="btn2 small" disabled={!name.trim()} onClick={add}>Add</button>
    <button type="button" className="lnk" onClick={() => setAdding(false)}>Cancel</button></div>
  return <select id={id} className="sel" value={value || ''} onChange={(e) => { if (e.target.value === '+new') { setName(''); setAdding(true) } else onChange(e.target.value) }}>
    <option value="">No category</option>{all.map((c) => <option key={c} value={c}>{c}</option>)}<option value="+new">+ New category…</option></select>
}

export function Topics({ q }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const [title, setTitle] = useNav('title', q.get('title') || ''); const [query, setQuery] = useNav('query', ''); const [cat, setCat] = useNav('cat', q.get('category') || '')
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(null); const [filter, setFilter] = useNav('filter', q.get('category') || '')
  const [icon, setIcon] = useTopicIcon(title)
  useEffect(() => { api('/topics').then(setD).catch(setErr) }, [])
  async function learn(e) {
    e.preventDefault(); setBusy(true); setMsg(null)
    try { const r = await post('/topics/learn', { title, query: query.trim(), category: cat, icon, create: true }); go('/topic/' + r.topic.key) }
    catch (x) { setMsg(x.message) } finally { setBusy(false) }
  }
  const cats = d ? [...new Set(d.map((t) => t.category || 'No category'))] : []
  // Existing topics with no icon: the best suggestion for each name, set in one click (R143).
  const noIcon = d ? d.filter((t) => !t.icon && suggestIcons(t.title, 1).length) : []
  async function setIcons() {
    setBusy(true); setMsg(null)
    try { for (const t of noIcon) await put('/topics/' + t.key, { icon: suggestIcons(t.title, 1)[0] }); setD(await api('/topics')) }
    catch (x) { setMsg(x.message) } finally { setBusy(false) }
  }
  const shown = d ? d.filter((t) => !filter || (t.category || 'No category') === filter) : []
  return <div className="stack">
    <h1 className="h1">Topics <Hint id="topics">A topic gathers every email about one matter: <b>who is involved, the last contact, what is open</b>, and a brief. Give it a category (e.g. Business opportunity) and run the <b>AI wizard</b> on it.</Hint></h1>
    {!d ? <Loading err={err} /> : <>
      {noIcon.length > 0 && <div className="row" style={{ flexWrap: 'wrap' }}><button className="btn2 small" disabled={busy} onClick={setIcons}>Add suggested icons ({noIcon.length})</button>
        <span className="meta">{noIcon.slice(0, 6).map((t) => suggestIcons(t.title, 1)[0] + ' ' + t.title).join(' · ')}{noIcon.length > 6 ? ' …' : ''} · change any one by clicking its icon</span></div>}
      {cats.length > 1 && <div className="pills">{['', ...cats].map((c) => <button key={c} className={'pill' + (filter === c ? ' on' : '')} onClick={() => setFilter(c)}>
        {c || 'All'} · {c ? d.filter((t) => (t.category || 'No category') === c).length : d.length}</button>)}</div>}
      {shown.length === 0 ? <div className="empty">No topics yet. Add one below, or use <b>Add to topic</b> on an Insights card.</div>
        : shown.map((t) => <div key={t.key} className="card">
          <div className="between" style={{ alignItems: 'center' }}>
            <span><TopicIconEdit t={t} onDone={(x) => { setD(d.map((y) => (y.key === x.key ? { ...y, icon: x.icon } : y))) }} />
              <button className="subj" onClick={() => go('/topic/' + t.key)}>{t.title}</button></span>
            <span className="row">{t.category && <span className="tag">{t.category}</span>}{t.new_emails > 0 && <span className="tag warn">{t.new_emails} new</span>}</span></div>
          {t.summary ? <div className="meta">Last contact {fmtDate(t.summary.last_ms)} ({t.summary.last_from}) · {t.summary.conversations} conversations · {t.summary.emails} emails
            {t.summary.open ? ` · ${t.summary.open} waiting on you` : ''}{t.analyses ? ` · ${t.analyses} AI analyses` : ''}
            {t.summary.people.length > 0 && <div>With {t.summary.people.join(', ')}</div>}</div> : <div className="meta">No emails match yet.</div>}
        </div>)}
    </>}
    <form className="card stack" onSubmit={learn}>
      <p className="cap">New topic</p>
      <div><label className="lbl" htmlFor="tt">Name</label><input id="tt" className="inp" placeholder="e.g. Green card process, JMI investment" value={title} onChange={(e) => setTitle(e.target.value)} /></div>
      <div><label className="lbl" htmlFor="tq">What to look for (optional — empty connects nothing; add conversations later)</label><input id="tq" className="inp" placeholder={'words, "exact phrase", account:Meridian, from:Susan'} value={query} onChange={(e) => setQuery(e.target.value)} /></div>
      <div><label className="lbl" htmlFor="tc">Category</label><CatSelect id="tc" topics={d} value={cat} onChange={setCat} /></div>
      <div><span className="lbl">Icon</span><IconPicker name={title} value={icon} onChange={setIcon} /></div>
      {msg && <div className="err">{msg}</div>}
      <div className="row"><button className="btn" disabled={busy || !title.trim()}>{busy ? 'Reading your mail…' : 'Create topic'}</button><span className="meta">Reads mail only. Never changes Gmail.</span></div>
    </form>
  </div>
}

// A fresh page per topic: open Rename / Change words / Edit boxes (and the topic shown while the next one loads)
// must never carry over to another topic, or Save would change the wrong one.
export function Topic(props) { return <TopicPage key={props.param} {...props} /> }

// One conversation on the topic's Conversations tab (R237): labels with a Handled chip (yellow button while it is in the
// Inbox = Move to 0. Handled, after the same preview + approve as Insights; grey once handled), and your note (R219).
function TopicConv({ x, status, onTakeOut, onMoved }) {
  const gid = x.gmail_thread_id
  const [pv, setPv] = useState(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState(null)
  const [note, setNote] = useState(false)
  const writesOff = status?.mode === 'live' && !status.live_writes_allowed
  async function preview() {
    setBusy(true); setErr(null)
    try { setPv(await post('/actions/preview', { items: [{ gmail_thread_id: gid, action: 'handled', eligible_message_id: null, close: true }] })) }
    catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  async function run() {
    setBusy(true); setErr(null)
    try {
      const row = (await post('/actions/execute', { batch_id: pv.batch_id, confirm_token: pv.confirm_token })).items?.[0]
      setPv(null)
      if (row?.result !== 'done') setErr(row?.result_detail || 'Not moved. Check it in Gmail.')
      else await onMoved()
    } catch (e) { setErr(e.message); setPv(null) } finally { setBusy(false) }
  }
  const has = pv?.items?.[0]?.targets?.length > 0
  return <div className="item" style={{ alignItems: 'flex-start' }}>
    <span className="stack" style={{ gap: 4, minWidth: 0 }}><button className="lnk" style={{ padding: 0, minHeight: 0, textAlign: 'left' }} onClick={() => go('/thread/' + gid)}><Star id={gid} toggle />{x.subject}</button>
      <div className="meta">{fmtDate(x.last_ms)} · {x.last_from} · {x.messages} emails · {x.state}</div>
      <span className="row" style={{ gap: 4, flexWrap: 'wrap' }}><Labels labels={x.labels} />
        {x.in_inbox ? <button className="tag handled-in" disabled={busy || writesOff || !!pv}
          title={writesOff ? 'Live Gmail changes are off (Settings)' : 'Move this conversation to 0. Handled (you approve first)'}
          aria-label={'Move to Handled: ' + x.subject} onClick={preview}>✓ Handled</button>
          : x.handled && <span className="tag glabel" title="In 0. Handled, not in the Inbox">✓ Handled</span>}</span>
      {pv && <div className="stack" style={{ gap: 6 }}>
        <div className="meta" style={{ wordBreak: 'break-all' }}>{has ? pv.items[0].description : 'Nothing to move: it is already handled, or the newest email is yours. Scan now to update this list.'}</div>
        <div className="row">{has && <button className="btn small" disabled={busy} onClick={run}>Approve and move</button>}
          <button className="btn2 small" disabled={busy} onClick={() => setPv(null)}>Cancel</button></div></div>}
      {err && <div className="warnbox">{err}</div>}
      <ThreadNote id={gid} edit={note} setEdit={setNote} always /></span>
    <button className="lnk" title="This conversation is not about the topic" onClick={onTakeOut}>Take out</button></div>
}

function TopicPage({ param, status }) {
  const [t, setT] = useState(null); const [err, setErr] = useState(null); const [busy, setBusy] = useState(false)
  const [editing, setEditing] = useState(false); const [text, setText] = useState('')
  const load = () => api('/topics/' + param).then((x) => { setT(x); setText(x.brief_md) }).catch(setErr)
  const [topics, setTopics] = useState(null)      // only for the category list
  const [tab, setTab] = useNav('tab', 'summary')
  useEffect(() => { load().then(() => api('/topics')).then(setTopics).catch(() => {}) }, [param])
  useTitle(t?.title)
  if (!t) return <Loading err={err} />
  const f = t.facts
  const takeOut = (gid) => post(`/topics/${t.key}/threads`, { gmail_thread_id: gid, remove: true }).then(setT)
  const sources = JSON.parse(t.sources || '[]')
  const learnAgain = async () => { setBusy(true); try { await post('/topics/learn', { key: t.key, title: t.title, query: t.query }); await load() } finally { setBusy(false) } }
  const learnBtn = <button className="btn2 small" disabled={busy} onClick={learnAgain}>{busy ? 'Learning… (up to a minute)' : t.new_emails ? `Learn again (${t.new_emails} new)` : 'Learn again'}</button>
  const factsCard = f && <div className="card stack">
    <p className="cap">Facts</p>
    <div className="facts">
      <div><div className="k">Last contact</div><div className="v">{fmtDate(f.last_ms)}</div><div className="meta">{f.last_from}</div></div>
      <div><div className="k">Last from them</div><div className="v">{fmtDate(f.last_from_them_ms)}</div></div>
      <div><div className="k">Last from you</div><div className="v">{fmtDate(f.last_from_you_ms)}</div></div>
      <div><div className="k">Started</div><div className="v">{fmtDate(f.first_ms)}</div></div>
      <div><div className="k">Mail</div><div className="v">{f.conversations} conversations · {f.emails} emails</div>{f.open > 0 && <div className="meta">{f.open} waiting on you</div>}</div>
      {f.orgs.length > 0 && <div><div className="k">Organizations</div><div className="v">{f.orgs.join(', ')}</div></div>}
    </div></div>
  const people = f && <div className="card stack"><p className="cap">People involved</p>
    <div className="tblwrap"><table className="tbl"><thead><tr><th>Person</th><th>From them</th><th>To them</th><th>Last</th><th></th></tr></thead><tbody>
      {f.people.map((p) => <PersonRow key={p.email} t={t} p={p} onDone={setT} />)}</tbody></table></div>
    {f.hidden_people.length > 0 && <div className="meta" style={{ marginTop: 6 }}>Hidden from this topic: {f.hidden_people.map((p, i) => <span key={p.email}>{i > 0 && ', '}{p.name}{' '}
      <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => post(`/topics/${t.key}/people`, { email: p.email, action: 'show' }).then(setT)}>Show</button></span>)}</div>}</div>
  const emails = f ? <div className="card stack"><p className="cap">{f.conversations} conversation{f.conversations === 1 ? '' : 's'} · {f.emails} email{f.emails === 1 ? '' : 's'}</p>
    {f.threads.map((x) => <TopicConv key={x.gmail_thread_id} x={x} status={status} onTakeOut={() => takeOut(x.gmail_thread_id)} onMoved={load} />)}</div>
    : <div className="card meta">No emails in this topic yet. Add words with <b>Change words</b>, or use <b>Add to topic</b> on a Review or Insights card.</div>
  const fullBrief = <div className="card stack">
    <div className="between" style={{ alignItems: 'center' }}><p className="cap">Full brief</p>
      <div className="row">{learnBtn}<button className="btn2 small" onClick={() => setEditing(!editing)}>{editing ? 'Cancel' : 'Edit'}</button></div></div>
    {editing ? <div className="stack"><textarea className="ta" rows={20} value={text} onChange={(e) => setText(e.target.value)} />
      <div><button className="btn" onClick={() => put('/topics/' + t.key, { brief_md: text }).then(() => { setEditing(false); load() })}>Save</button></div></div>
      : <div className="md stack">{!f && t.brief_md && <div className="meta">Written before this topic was emptied.</div>}<div dangerouslySetInnerHTML={{ __html: cited(t.brief_md, sources) }} /></div>}
    {t.revisions.length > 0 && <div className="meta">Earlier versions: {t.revisions.map((r) => 'v' + r.version).join(', ')}</div>}
  </div>
  const count = { emails: f?.conversations, people: f?.people.length, tasks: t.tasks?.length || 0, wizard: t.analyses.length || null }
  const tb = TOPIC_TABS.some(([k]) => k === tab) ? tab : 'summary'
  return <div className="stack">
    <div className="between" style={{ flexWrap: 'wrap', gap: 8 }}><div><Rename t={t} onDone={(x) => { setT(x); if (x.key !== param) leaveTo('/topic/' + x.key) }} />
      <Words t={t} onDone={setT} /></div>
      <div className="row"><label className="sr" htmlFor="tcat">Category</label><CatSelect id="tcat" topics={topics} value={t.category} onChange={(c) => put('/topics/' + t.key, { category: c }).then(setT)} />
        <button className="btn2 small danger" onClick={() => confirm(`Delete the topic “${t.title}”? Your emails are not touched.`) && del('/topics/' + t.key).then(() => leaveTo('/topics'))}>Delete topic</button></div></div>
    {t.title.trim().toLowerCase() === 'sales' && <Hint id="topic-sales">This topic fills itself: after every scan, conversations about selling to a new customer (a prospect, a quote or pricing you sent, a demo) are added. <b>Take out</b> one that is not sales and it never comes back. Less clear ones ask <b>💼 Sales?</b> on the Review card.</Hint>}
    <div className="tabbar" role="tablist" aria-label="Topic sections">{TOPIC_TABS.map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={tb === k} className={tb === k ? 'on' : ''} onClick={() => setTab(k)}>{l}{count[k] != null && <span className="n">{count[k]}</span>}</button>)}</div>
    <div role="tabpanel" aria-label={TOPIC_TABS.find(([k]) => k === tb)[1]}>
      {tb === 'summary' && <div className="cols">
        <div className="wide stack"><Instructions t={t} onDone={setT} learnBtn={learnBtn} /><TopicSummary t={t} sources={sources} learnBtn={learnBtn} /></div>
        <div className="narrow stack"><KeyFacts key={'kf' + t.id} topic={t.id} name={t.title} />{factsCard}<TopicTasks t={t} onDone={load} short /></div></div>}
      {tb === 'emails' && emails}
      {tb === 'people' && (people || <div className="card meta">No people yet: the topic has no emails.</div>)}
      {tb === 'tasks' && <TopicTasks t={t} onDone={load} />}
      {tb === 'wizard' && <Wizard t={t} onDone={setT} />}
      {tb === 'brief' && fullBrief}
    </div>
  </div>
}

const TOPIC_TABS = [['summary', 'Summary'], ['emails', 'Conversations'], ['people', 'People'], ['tasks', 'Tasks'], ['wizard', 'AI wizard'], ['brief', 'Full brief']]

// [3] after a line: opens the email it comes from.
function Cites({ ns, sources }) {
  const got = (ns || []).map((n) => sources.find((s) => s.n === n)).filter(Boolean)
  if (!got.length) return null
  return <span className="meta"> {got.map((s) => <a key={s.n} href={'#/thread/' + s.gmail_thread_id} title={s.subject || ''}>[{s.n}]</a>)}</span>
}

// Ask the AI (R201): what to arrange for this topic, in the user's words. Answered in the summary at the next Learn again.
function Instructions({ t, onDone, learnBtn }) {
  const [edit, setEdit] = useState(false); const [text, setText] = useState(t.instructions || '')
  const [err, setErr] = useState(null); const [saved, setSaved] = useState(false)
  const save = () => put('/topics/' + t.key, { instructions: text }).then((x) => { onDone(x); setEdit(false); setSaved(true) }).catch((e) => setErr(e.message))
  return <div className="card stack" aria-label="Ask the AI">
    <div className="between" style={{ alignItems: 'center' }}><p className="cap">Ask the AI <Hint id="topic-instructions"><span className="hp">Tell the AI, in your words, what to arrange for this topic, one line each.</span><span className="hp"><b>Fields</b>: a short line with no question mark, like <i>Car type</i>, <i>Lease start</i>, <i>Lease end</i>, <i>Monthly payment</i>, shows as a table at the top of the summary, with just the value.</span><span className="hp"><b>Questions</b>, like <i>Who do I call to return it? Can I extend or change the car?</i>, get a sentence.</span><span className="hp">Every answer comes from the emails, with the email it comes from. Click <b>Learn again</b> after you change them.</span></Hint></p>
      {!edit && <button className="lnk tight" onClick={() => { setText(t.instructions || ''); setEdit(true); setSaved(false) }}>{t.instructions ? '✎ Change' : '＋ Add'}</button>}</div>
    {edit ? <div className="stack">
      <label className="sr" htmlFor="tins">What the AI should arrange for this topic</label>
      <textarea id="tins" className="ta" rows={8} maxLength={3000} autoFocus value={text} onChange={(e) => setText(e.target.value)}
        placeholder={'One per line. Short lines (no ?) become fields in a table:\nCar type\nLease start\nLease end\nMonthly payment\nQuestions get a sentence:\nWho do I call to return it (name, phone)?\nCan I extend or change the car?'} />
      <div className="row"><button className="btn small" onClick={save}>Save</button><button className="lnk" onClick={() => setEdit(false)}>Cancel</button></div>
    </div> : t.instructions ? <ul className="ins-list">{t.instructions.split('\n').filter((x) => x.trim()).map((x, i) => <li key={i}>{x}</li>)}</ul>
      : <div className="meta">Nothing asked yet. ＋ Add what you want to know about {t.title}: dates, who to call, what you can change, money.</div>}
    {saved && <div className="row"><span className="ok" role="status">Saved. Learn again to have the summary answer them.</span>{learnBtn}</div>}
    {err && <div className="err">{err}</div>}
  </div>
}

// The summary from the brief (brief_json): For you, answers to Ask the AI, key dates, money, open items, people, next steps.
// Dates, money and names are marked (Rich); 📌 keeps a line in Key facts & links.
function TopicSummary({ t, sources, learnBtn }) {
  let b = null
  try { b = t.brief_json ? JSON.parse(t.brief_json) : null } catch { b = null }
  if (!b) return <div className="card stack"><p className="cap">Summary</p><div className="meta">No summary yet.</div><div>{learnBtn}</div></div>
  const names = nameList((b.people || []).map((p) => p.name))
  const pin = { topic: t.id }
  const Pts = ({ title, items }) => !items?.length ? null : <div><b>{title}</b><ul>{items.map((p, i) => {
    const line = (p.date ? p.date + ' — ' : '') + p.text
    return <li key={i}><Rich text={line} names={names} /><Cites ns={p.sources} sources={sources} /><KeepPin owner={pin} text={line} /></li>
  })}</ul></div>
  const asked = !!(t.instructions || '').trim()
  // A short line with no question mark ("Car type", "Monthly payment") is a field: shown as a table, label → value.
  const isField = (a) => !/\?\s*$/.test(a.question) && a.question.trim().split(/\s+/).length <= 4
  const fields = (b.answers || []).filter(isField); const questions = (b.answers || []).filter((a) => !isField(a))
  return <div className="card brief stack" aria-label="Topic summary">
    <div className="between" style={{ alignItems: 'center' }}><div className="meta"><b style={{ color: '#1A1631' }}>Summary</b>
      {t.learned_at && ' · written ' + fmtDate(Date.parse(t.learned_at), true)}{t.engine === 'extractive' && ' · without AI'}</div>{learnBtn}</div>
    {b.for_me && <div className="me"><b>For you:</b> <Rich text={b.for_me} names={names} /></div>}
    <div><Rich text={b.summary} names={names} /></div>
    {fields.length > 0 && <table className="tbl tfields" aria-label="Topic fields"><tbody>{fields.map((a, i) =>
      <tr key={i}><th scope="row">{a.question}</th><td className={/^not in the emails/i.test(a.answer) ? 'meta' : ''}><Rich text={a.answer} names={names} /><Cites ns={a.sources} sources={sources} />
        <KeepPin owner={pin} text={a.question + ': ' + a.answer} /></td></tr>)}</tbody></table>}
    {questions.length > 0 && <div><b>Your questions</b><ul className="answers">{questions.map((a, i) =>
      <li key={i}><b>{a.question}</b> <Rich text={a.answer} names={names} /><Cites ns={a.sources} sources={sources} /><KeepPin owner={pin} text={a.question.replace(/\?$/, '') + ': ' + a.answer} /></li>)}</ul></div>}
    {asked && !b.answers?.length && <div className="meta">Your questions are answered at the next <b>Learn again</b>.</div>}
    <Pts title="Key dates" items={b.key_dates} />
    <Pts title="Money" items={b.money} />
    <OpenItems key={'oi' + t.id} items={(b.open_issues || []).map((p) => p.text)} scope={'topic-' + t.id} names={names} />
    {b.people?.length > 0 && <div><b>People</b><ul>{b.people.map((p, i) => {
      const line = `${p.name} — ${p.role}${p.contact ? ' · ' + p.contact : ''}`
      return <li key={i}><Rich text={line} names={names} /><Cites ns={p.sources} sources={sources} /><KeepPin owner={pin} text={line} /></li>
    })}</ul></div>}
    <Pts title="Commitments" items={b.commitments} />
    {b.next_steps?.length > 0 && <div><b>Next steps</b><ul>{b.next_steps.map((x, i) => <li key={i}><Rich text={x} names={names} /></li>)}</ul></div>}
    <Pts title="Facts" items={b.facts} />
  </div>
}

// Tasks of the topic (R170) + ＋ Add task (R201): a task with no email, kept on the topic.
function TopicTasks({ t, onDone, short }) {
  const [adding, setAdding] = useState(false); const [title, setTitle] = useState(''); const [due, setDue] = useState(''); const [prio, setPrio] = useState('P2')
  const [busy, setBusy] = useState(false); const [err, setErr] = useState(null)
  const list = t.tasks || []
  const shown = short ? list.filter((k) => k.status !== 'Done').slice(0, 5) : list
  async function add(e) {
    e.preventDefault()
    if (!title.trim()) return
    setBusy(true); setErr(null)
    try {
      const r = await post('/tasks', { title: title.trim(), due_date: due || null, priority: prio, dedup_key: `topic:${t.id}:${Date.now()}` })
      await post(`/tasks/${r.id}/topics`, { key: t.key })
      setTitle(''); setDue(''); setAdding(false); await onDone()
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  return <div className="card stack" style={{ gap: 4 }}>
    <div className="between" style={{ alignItems: 'center' }}><p className="cap">Tasks <Hint id="topic-tasks">Tasks on this topic's emails, and tasks you add here (e.g. <i>Call the dealer about the return</i>). Open one for details and notes.</Hint></p>
      {!adding && <button className="lnk tight" onClick={() => setAdding(true)}>＋ Add task</button>}</div>
    {adding && <form className="stack" style={{ gap: 6 }} onSubmit={add} onKeyDown={(e) => e.key === 'Escape' && setAdding(false)}>
      <label className="sr" htmlFor={'tt' + t.id}>Task</label>
      <input id={'tt' + t.id} className="inp" autoFocus maxLength={200} placeholder="What to do, e.g. Call the dealer about the return" value={title} onChange={(e) => setTitle(e.target.value)} />
      <div className="row" style={{ flexWrap: 'wrap' }}>
        <label className="sr" htmlFor={'td' + t.id}>Due date</label><input id={'td' + t.id} type="date" className="inp" style={{ width: 160 }} value={due} onChange={(e) => setDue(e.target.value)} />
        <label className="sr" htmlFor={'tp' + t.id}>Priority</label><select id={'tp' + t.id} className="sel" value={prio} onChange={(e) => setPrio(e.target.value)}>{['P1', 'P2', 'P3'].map((p) => <option key={p}>{p}</option>)}</select>
        <button className="btn small" disabled={busy || !title.trim()}>{busy ? 'Adding…' : 'Add'}</button><button type="button" className="lnk" onClick={() => setAdding(false)}>Cancel</button></div>
      {err && <div className="err">{err}</div>}</form>}
    {shown.map((k) => <div key={k.id} className="item">
      <span><Prio p={k.priority} /> <button className="lnk" style={{ padding: 0, minHeight: 0, textAlign: 'left', whiteSpace: 'normal' }} onClick={() => go('/tasks/' + k.id)}>{k.title}</button>
        <div className="meta">{k.status}{k.due_date ? ' · Due ' + k.due_date : ''}{k.owner ? ' · ' + k.owner : ''}{k.thread_subject ? ' · ' + k.thread_subject : ' · No email'}</div></span></div>)}
    {!list.length && !adding && <div className="meta">No tasks yet.</div>}
    {short && list.length > shown.length && <div className="meta">{list.length - shown.length} more on the Tasks tab</div>}
  </div>
}

// The icon of a new topic: the best suggestion for its name, until the user picks one (or No icon).
function useTopicIcon(name, start) {
  const [picked, setPicked] = useState(start !== undefined ? start : null)
  const icon = picked !== null ? picked : (suggestIcons(name, 1)[0] || '')
  return [icon, setPicked]
}

// Topic page: the icon before the name; click to change it.
function TopicIconEdit({ t, onDone }) {
  const [open, setOpen] = useState(false)
  const set = (icon) => put('/topics/' + t.key, { icon }).then((x) => { setOpen(false); onDone(x) })
  return <>
    <button className="lnk topic-icon" title={t.icon ? 'Change the icon' : 'Add an icon'} aria-label={t.icon ? 'Change the icon' : 'Add an icon'} onClick={() => setOpen(true)}>{t.icon || '＋'}</button>
    {open && <div className="overlay" role="dialog" aria-modal="true" aria-label="Topic icon" onKeyDown={(e) => e.key === 'Escape' && setOpen(false)}><div className="modal">
      <h2 className="h2">Icon for “{t.title}”</h2>
      <IconPicker name={t.title} value={t.icon || ''} onChange={set} />
      <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn2" onClick={() => setOpen(false)}>Close</button></div>
    </div></div>}
  </>
}

function Rename({ t, onDone }) {
  const [edit, setEdit] = useState(false); const [name, setName] = useState(t.title); const [err, setErr] = useState('')
  if (!edit) return <h1 className="h1"><TopicIconEdit t={t} onDone={onDone} />{t.title} <button className="lnk" style={{ fontSize: 14, fontWeight: 400 }} onClick={() => { setName(t.title); setErr(''); setEdit(true) }}>Rename</button></h1>
  const save = () => put('/topics/' + t.key, { title: name }).then((x) => { setEdit(false); onDone(x) }).catch((e) => setErr(e.message || String(e)))
  return <div className="row" style={{ flexWrap: 'wrap' }}><label className="sr" htmlFor="tname">Topic name</label>
    <input id="tname" className="inp" style={{ minWidth: 320 }} value={name} autoFocus onChange={(e) => setName(e.target.value)}
      onKeyDown={(e) => { if (e.key === 'Enter' && name.trim()) save(); if (e.key === 'Escape') setEdit(false) }} />
    <button className="btn2 small" disabled={!name.trim() || name.trim() === t.title} onClick={save}>Save</button>
    <button className="lnk" onClick={() => setEdit(false)}>Cancel</button>{err && <span className="meta danger">{err}</span>}</div>
}

// One person on People involved: set their category, hide them here, take out or move their conversations.
function PersonRow({ t, p, onDone }) {
  const [open, setOpen] = useState(false); const [topics, setTopics] = useState(null); const [cats, setCats] = useState(null)
  const [to, setTo] = useState(''); const [err, setErr] = useState(null)
  const n = p.threads.length
  const act = (action, extra = {}) => post(`/topics/${t.key}/people`, { email: p.email, action, ...extra }).then((x) => { setOpen(false); onDone(x) }).catch((e) => setErr(e.message))
  function toggle() {
    setOpen(!open)
    if (!topics) api('/topics').then((x) => setTopics(x.filter((y) => y.key !== t.key))).catch(() => setTopics([]))
    if (!cats) api('/crm/options').then((o) => setCats(o.categories)).catch(() => setCats([]))
  }
  return <>
    <tr><td><b style={{ fontWeight: 600 }}>{p.person_id ? <button className="lnk" style={{ padding: 0, minHeight: 0, fontWeight: 600 }} onClick={() => go('/person/' + p.person_id)}>{p.name}</button> : p.name}</b>
      <div className="meta">{p.org ? p.org + ' · ' : ''}{p.email}{p.category ? ' · ' + (CAT_LABEL[p.category] || p.category) : ''}</div></td>
      <td>{p.from_them}</td><td>{p.to_them}</td><td>{fmtDate(p.last_ms)}</td>
      <td><button className="lnk" style={{ padding: 0, minHeight: 0 }} aria-expanded={open} onClick={toggle}>{open ? 'Close' : 'Change'}</button></td></tr>
    {open && <tr><td colSpan={5}><div className="stack" style={{ gap: 8 }}>
      {p.person_id && cats && <div className="row"><label className="lbl" htmlFor={'pc-' + p.email} style={{ margin: 0 }}>Category</label>
        <select id={'pc-' + p.email} className="sel" value={p.category_set || ''} onChange={(e) => api('/people/' + p.person_id, { method: 'PATCH', body: { category: e.target.value } }).then(() => api('/topics/' + t.key)).then(onDone).catch((x) => setErr(x.message))}>
          <option value="">Auto — {CAT_LABEL[p.category] || p.category} (from the company)</option>
          {cats.map((c) => <option key={c} value={c}>{CAT_LABEL[c] || c}</option>)}</select></div>}
      <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
        <button className="btn2 small" title="List them apart; their conversations stay in the topic" onClick={() => act('hide')}>Hide from this topic</button>
        <button className="btn2 small danger" onClick={() => confirm(`Take out the ${n} conversation${n === 1 ? '' : 's'} ${p.name} is in? Conversations they share with others go too. To put one back, use Add to topic on the email.`) && act('take_out')}>Take out their conversations ({n})</button>
        {topics && topics.length > 0 && <span className="row"><label className="sr" htmlFor={'pt-' + p.email}>Move to topic</label>
          <select id={'pt-' + p.email} className="sel" value={to} onChange={(e) => setTo(e.target.value)}><option value="">Move them to topic…</option>
            {topics.map((x) => <option key={x.key} value={x.key}>{x.title}</option>)}</select>
          <button className="btn2 small" disabled={!to} onClick={() => act('move', { to })}>Move ({n})</button></span>}
      </div>
      {err && <div className="err">{err}</div>}
    </div></td></tr>}
  </>
}

function Words({ t, onDone }) {
  const [edit, setEdit] = useState(false); const [q, setQ] = useState(t.query)
  const lnk = { padding: 0, minHeight: 0 }
  if (!edit) return <div className="meta">{t.query ? `Looks for “${t.query}”` : 'Only added conversations'}{t.pinned.length ? ` + ${t.pinned.length} added` : ''}
    {t.version > 0 && ` · brief v${t.version}`}{t.engine && ` · ${t.engine}`} · <button className="lnk" style={lnk} onClick={() => { setQ(t.query); setEdit(true) }}>Change words</button>
    {t.query && <> · <button className="lnk danger" style={lnk} title="Keep only the conversations you added by hand"
      onClick={() => confirm('Remove every conversation the words connected? Conversations you added stay.') && put('/topics/' + t.key, { query: '' }).then(onDone)}>Remove word matches</button></>}</div>
  return <div className="row" style={{ marginTop: 4 }}><label className="sr" htmlFor="tw">Words</label><input id="tw" className="inp" style={{ maxWidth: 360 }} value={q} placeholder={'words, "exact phrase", account:Name'} onChange={(e) => setQ(e.target.value)} />
    <button className="btn2 small" onClick={() => put('/topics/' + t.key, { query: q }).then((x) => { onDone(x); setEdit(false) })}>Save</button><button className="lnk" onClick={() => setEdit(false)}>Cancel</button></div>
}

// AI wizard: pick one of your prompts, change it if you like, run it on this topic. Every run is kept below.
const NEW = '__new'      // the ＋ New prompt choice: an empty prompt, saved with Save as a new prompt

function Wizard({ t, onDone }) {
  const [P, setP] = useState(null); const [key, setKey] = useState(''); const [body, setBody] = useState(''); const [title, setTitle] = useState(''); const [web, setWeb] = useState(false)
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(null); const [open, setOpen] = useState(t.analyses.length === 0)
  useEffect(() => { api('/wizard/prompts').then((d) => { setP(d); const p = d.prompts.find((x) => x.category && x.category === t.category) || d.prompts[0]; if (p) pick(p) }) }, [])
  function pick(p) { setKey(p.key); setBody(p.body); setTitle(p.title); setWeb(!!p.web) }
  const cur = P?.prompts.find((p) => p.key === key)
  async function run() {
    setBusy(true); setMsg(null)
    try { await post(`/topics/${t.key}/analyze`, { prompt_key: key && key !== NEW ? key : null, title: title || 'My prompt', body, web }); onDone(await api('/topics/' + t.key)); setOpen(false) }
    catch (e) { setMsg({ error: e.message }) } finally { setBusy(false) }
  }
  async function save(asNew) {
    const k = asNew ? (prompt('Name for the new prompt', title ? title + ' (mine)' : '') || '') : key
    if (!k.trim()) return
    const d = await put('/wizard/prompts/' + encodeURIComponent(asNew ? k : key), { title: asNew ? k : title, body, web, category: cur?.category || t.category || null })
    setP(d); if (asNew) pick(d.prompts[d.prompts.length - 1]); setMsg({ ok: 'Prompt saved.' })
  }
  return <div className="card stack">
    <div className="between" style={{ alignItems: 'center' }}><p className="cap">AI wizard</p>
      <button className="btn2 small" onClick={() => setOpen(!open)}>{open ? 'Close' : 'Analyse with AI'}</button></div>
    {open && P && <div className="stack">
      <div><label className="lbl" htmlFor="wp">Prompt</label>
        <select id="wp" className="sel" value={key} onChange={(e) => e.target.value === NEW ? pick({ key: NEW, title: '', body: '', web: false }) : pick(P.prompts.find((p) => p.key === e.target.value))}>
          {P.prompts.map((p) => <option key={p.key} value={p.key}>{p.title}{p.category ? ` — ${p.category}` : ''}</option>)}
          <option value={NEW}>＋ New prompt (write your own)…</option></select>
        <Hint id="wizard-prompt">A prompt is what you ask the AI about this topic's emails, in your own words. Pick one, change the text for this run, or pick <b>＋ New prompt</b>, write what you want arranged (e.g. <i>When does the lease end, who do I call, can I change the car, what does it cost</i>) and click <b>Save as a new prompt</b> to keep it for every topic.</Hint></div>
      <div><label className="lbl" htmlFor="wb">What to ask (change it for this run, or save it as yours)</label>
        <textarea id="wb" className="ta" rows={12} value={body} onChange={(e) => setBody(e.target.value)}
          placeholder={key === NEW ? 'Write what you want the AI to find and arrange, one line per question. Headings with ## become sections.' : ''} /></div>
      <label className="row" style={{ gap: 6, fontSize: 13 }}><input type="checkbox" checked={web} onChange={(e) => setWeb(e.target.checked)} />
        Look up on the web (e.g. the approacher's portfolio). Search words may include names from these emails.</label>
      {!P.ai_ready && <div className="warnbox">AI is off: put your Claude API key in <code>backend\secrets\anthropic_key.txt</code> and restart run_dev.bat. You can still edit and save prompts.</div>}
      {msg?.error && <div className="err">{msg.error}</div>}{msg?.ok && <div className="ok">{msg.ok}</div>}
      <div className="row" style={{ flexWrap: 'wrap' }}>
        <button className="btn" disabled={busy || !body.trim() || !P.ai_ready} onClick={run}>{busy ? 'Analysing… (up to a few minutes)' : 'Run'}</button>
        {cur && body !== cur.body && <button className="btn2" onClick={() => save(false)}>Save changes to “{cur.title}”</button>}
        <button className="btn2" onClick={() => save(true)}>Save as a new prompt</button>
        {cur && <button className="lnk danger" onClick={() => confirm(`Delete the prompt “${cur.title}”?`) && del('/wizard/prompts/' + cur.key).then((d) => { setP(d); if (d.prompts[0]) pick(d.prompts[0]) })}>Delete prompt</button>}
      </div>
      <div className="meta">Reads this topic's emails only. Never changes Gmail. Each run is saved below with the exact prompt used.</div>
    </div>}
    {t.analyses.map((a) => <details key={a.id} open={a.id === t.analyses[0].id} style={{ borderTop: '1px solid var(--border)', paddingTop: 8 }}>
      <summary style={{ cursor: 'pointer' }}><b style={{ fontWeight: 600 }}>{a.prompt_title}</b> <span className="meta">· {a.created_at.slice(0, 16).replace('T', ' ')} UTC · {a.engine}{a.web ? ' · with web' : ''}</span></summary>
      <AnalysisActions t={t} a={a} onDone={onDone} />
      <PinMd html={cited(a.result_md, JSON.parse(a.sources || '[]'))} owner={{ topic: t.id }} />
      <details><summary className="meta" style={{ cursor: 'pointer' }}>Prompt used</summary><div className="body" style={{ whiteSpace: 'pre-wrap' }}>{a.prompt_body}</div></details>
      <button className="lnk danger" onClick={() => confirm('Delete this analysis?') && del(`/topics/${t.key}/analyses/${a.id}`).then(onDone)}>Delete analysis</button>
    </details>)}
  </div>
}

// Turn a wizard result into readable items (R202): pick key facts (Claude suggests, you tick), or make the prompt's
// headings the topic's Ask the AI questions so the Summary answers them.
function AnalysisActions({ t, a, onDone }) {
  const [pick, setPick] = useState(false); const [msg, setMsg] = useState(null)
  const ask = () => post(`/topics/${t.key}/analyses/${a.id}/questions`).then((x) => { onDone(x); setMsg({ ok: 'Added to Ask the AI on the Summary tab. Click Learn again there to have the Summary answer them.' }) })
    .catch((e) => setMsg({ error: e.message }))
  return <div className="stack" style={{ gap: 6, margin: '6px 0' }}>
    <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
      <button className="btn2 small" onClick={() => { setPick(true); setMsg(null) }}>📌 Pick key facts</button>
      <button className="btn2 small" onClick={ask}>Use these questions in the Summary</button>
      <Hint id="analysis-actions"><span className="hp"><b>📌 Pick key facts</b>: Claude suggests short lines from this result (dates, money, who to call, options); tick the ones to keep in <b>Key facts &amp; links</b> on the Summary tab. A short paid call.</span><span className="hp">Or 📌 next to any line or table row below keeps that line.</span><span className="hp"><b>Use these questions in the Summary</b>: the headings of this prompt become your <b>Ask the AI</b> questions; after <b>Learn again</b> the Summary answers them.</span></Hint></div>
    {msg?.ok && <div className="ok" role="status">{msg.ok}</div>}{msg?.error && <div className="err">{msg.error}</div>}
    {pick && <PickFacts t={t} a={a} onClose={(n) => { setPick(false); if (n) setMsg({ ok: `Kept ${n} line${n === 1 ? '' : 's'} in Key facts & links (Summary tab).` }) }} />}
  </div>
}

function PickFacts({ t, a, onClose }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null); const [on, setOn] = useState({}); const [edit, setEdit] = useState({})
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    post(`/topics/${t.key}/analyses/${a.id}/facts`).then((v) => { setD(v); setOn(Object.fromEntries(v.facts.map((f, i) => [i, v.engine !== 'plain']))) }).catch((e) => setErr(e.message))
  }, [])
  const chosen = d ? d.facts.map((f, i) => ({ ...f, text: (edit[i] ?? f.text).trim() })).filter((f, i) => on[i] && f.text) : []
  const keep = async () => { setBusy(true); setErr(null); try { await addFacts({ topic: t.id }, chosen); onClose(chosen.length) } catch (e) { setErr(e.message) } finally { setBusy(false) } }
  const KIND = { date: '📅', money: '💲', contact: '📞', option: '↪', link: '🔗' }
  return <div className="overlay" role="dialog" aria-modal="true" aria-label="Pick key facts" onKeyDown={(e) => e.key === 'Escape' && onClose(0)}><div className="modal" style={{ maxWidth: 760 }}>
    <h2 className="h2">Pick key facts</h2>
    {!d && !err && <div className="meta" role="status">Reading the result… (a few seconds)</div>}
    {d && <>
      <p className="meta">{d.engine === 'plain' ? 'Every line of the result. Tick the ones to keep.' : 'Suggested by Claude from this result. Untick what you do not need; you can edit a line before keeping it.'}{d.warning ? ' ' + d.warning : ''}</p>
      {!d.facts.length && <div className="meta">Nothing new to keep: these lines are already in Key facts &amp; links.</div>}
      <div className="stack pickfacts" style={{ gap: 6, maxHeight: '55vh', overflowY: 'auto' }}>
        {d.facts.map((f, i) => <div key={i} className="row" style={{ gap: 8, alignItems: 'center', flexWrap: 'nowrap' }}>
          <input type="checkbox" aria-label={'Keep: ' + f.text} checked={!!on[i]} onChange={(e) => setOn({ ...on, [i]: e.target.checked })} />
          <span aria-hidden="true" style={{ width: 20 }}>{KIND[f.kind] || '•'}</span>
          <input className="inp" style={{ flex: 1 }} maxLength={300} aria-label="Line" value={edit[i] ?? f.text} onChange={(e) => setEdit({ ...edit, [i]: e.target.value })} />
          {f.url && <a className="meta" href={f.url} target="_blank" rel="noopener noreferrer">link ↗</a>}</div>)}
      </div></>}
    {err && <div className="err">{err}</div>}
    <div className="row" style={{ justifyContent: 'flex-end' }}>
      <button className="btn2" onClick={() => onClose(0)}>Cancel</button>
      <button className="btn" disabled={busy || !chosen.length} onClick={keep}>{busy ? 'Keeping…' : `Keep ${chosen.length}`}</button></div>
  </div></div>
}

// A Markdown result with 📌 on every bullet and table row (not the heading row): one click keeps that line (R202).
function PinMd({ html, owner }) {
  const ref = useRef(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const rows = [...el.querySelectorAll('li'), ...[...el.querySelectorAll('table')].flatMap((tb) => [...tb.querySelectorAll('tr')].slice(1))]
    for (const r of rows) {
      if (r.querySelector(':scope > .kf-pin, :scope > td > .kf-pin')) continue
      const b = document.createElement('button')
      b.type = 'button'; b.className = 'kf-pin'; b.textContent = '📌'; b.title = 'Keep in Key facts & links'; b.setAttribute('aria-label', 'Keep in Key facts and links')
      ;(r.tagName === 'TR' ? r.lastElementChild : r).appendChild(b)
    }
  }, [html])
  const onClick = (e) => {
    const b = e.target.closest('.kf-pin')
    if (!b || b.classList.contains('on')) return
    const row = b.closest('tr') || b.closest('li')
    const c = row.cloneNode(true)
    c.querySelectorAll('.kf-pin, ul, ol').forEach((x) => x.remove())
    const text = (row.tagName === 'TR' ? [...c.children].map((x) => x.textContent.trim()).filter(Boolean).join(' — ') : c.textContent)
      .replace(/\[\d+\]/g, '').replace(/\s+/g, ' ').trim()
    if (text) keepFact(owner, text.slice(0, 300)).then(() => { b.classList.add('on'); b.textContent = '✓' }).catch(() => {})
  }
  return <div ref={ref} className="md" onClick={onClick} dangerouslySetInnerHTML={{ __html: html }} />
}

// "Add to topic": pick a topic, or start a new one (with a category) from this conversation.
// With `current` (keys of the topics it is already in) the dialog stays open after Add, so a conversation can go into several topics;
// a topic it is in shows Added ✓ + Remove (taken out = excluded, so the topic's words don't bring it back).
// `initial`: what was typed before a create that failed.
// `task` (id of a task with no email, R170): the topic is kept on the task; Create saves at once (nothing to read from mail).
export function AddToTopic({ thread, task, subject, current, initial, onClose, onDone, onCreate }) {
  const [list, setList] = useState(null); const [mode, setMode] = useState(initial ? 'new' : 'pick')
  const [title, setTitle] = useState(initial ? initial.title : (subject || '').replace(/^(re|fw|fwd):\s*/i, '')); const [cat, setCat] = useState(initial ? initial.cat : '')
  const [words, setWords] = useState(initial?.words || ''); const [icon, setIcon] = useTopicIcon(title, initial?.icon); const [busy, setBusy] = useState(false); const [err, setErr] = useState(null)
  useEffect(() => { api('/topics').then((x) => { setList(x); if (!x.length) setMode('new') }).catch((e) => setErr(e.message)) }, [])
  async function addTo(t, remove) { setBusy(true); setErr(null); try { await (task ? post(`/tasks/${task}/topics`, { key: t.key, ...(remove ? { remove: true } : {}) }) : post(`/topics/${t.key}/threads`, { gmail_thread_id: thread, ...(remove ? { remove: true } : {}) })); await onDone(t) } catch (e) { setErr(e.message) } finally { setBusy(false) } }
  // Saved in the background (topicJobs.js): the dialog closes at once, a failure comes back as a message.
  async function create() {
    if (!task) { onCreate && onCreate(); createTopic({ thread, subject, title, words, cat, icon }); onClose(); return }
    setBusy(true); setErr(null)
    try { const r = await post(`/tasks/${task}/topics`, { title: title.trim(), category: cat, icon, words }); await onDone(r.topic); onClose() } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  return <div className="overlay" role="dialog" aria-modal="true" aria-label="Add to topic"><div className="modal">
    <h2 className="h2">Add to topic</h2>
    <div className="meta">{subject}</div>
    <div className="pills"><button className={'pill' + (mode === 'pick' ? ' on' : '')} onClick={() => setMode('pick')}>Existing topic</button><button className={'pill' + (mode === 'new' ? ' on' : '')} onClick={() => setMode('new')}>New topic</button></div>
    {mode === 'pick' ? (!list ? <Loading /> : list.length === 0 ? <div className="empty">No topics yet.</div>
      : <div style={{ maxHeight: 320, overflow: 'auto' }}>{list.map((t) => <div key={t.key} className="item"><span>{t.icon && <span aria-hidden="true">{t.icon} </span>}{t.title}{t.category && <span className="tag" style={{ marginLeft: 6 }}>{t.category}</span>}</span>
        {current?.includes(t.key) ? <span className="row" style={{ gap: 6, flexWrap: 'nowrap' }}><span className="tag">Added ✓</span>
          <button className="btn2 small" disabled={busy} title={'Take this ' + (task ? 'task' : 'conversation') + ' out of ' + t.title} onClick={() => addTo(t, true)}>Remove</button></span> : <button className="btn2 small" disabled={busy} onClick={() => addTo(t)}>Add</button>}</div>)}</div>)
      : <div className="stack">
        <div><label className="lbl" htmlFor="at-t">Topic name</label><input id="at-t" className="inp" value={title} onChange={(e) => setTitle(e.target.value)} /></div>
        <div><span className="lbl">Icon</span><IconPicker name={title} value={icon} onChange={setIcon} /></div>
        <div><label className="lbl" htmlFor="at-c">Category</label><CatSelect id="at-c" topics={list} value={cat} onChange={setCat} /></div>
        <div><label className="lbl" htmlFor="at-w">Also gather emails with these words (optional)</label><input id="at-w" className="inp" placeholder={'e.g. JMI, "green card", I-140'} value={words} onChange={(e) => setWords(e.target.value)} /></div>
        <div className="meta">{task ? 'Empty = only this task. Words bring in emails that use them.' : 'Empty = only this conversation. Add more from other cards, or set words on the topic page.'}</div>
        <div><button className="btn" disabled={busy || !title.trim()} onClick={create}>Create topic</button></div></div>}
    {err && <div className="err">{err}</div>}
    <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn2" onClick={onClose}>{current ? 'Done' : 'Close'}</button></div>
  </div></div>
}
