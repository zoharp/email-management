import React, { useEffect, useState } from 'react'
import { api, post, put, del, md, fmtDate } from '../lib.js'
import { leaveTo, useNav, useTitle } from '../nav.jsx'
import { go, Hint, Loading } from '../App.jsx'
import { Labels } from './Insights.jsx'
import { CAT_LABEL } from './People.jsx'

const CATS = ['Business opportunity', 'Customer', 'Partner', 'Investor', 'Vendor', 'Legal', 'Personal', 'Other']

// [n] in Markdown -> link to the email it cites.
function cited(text, sources) {
  return md(text).replace(/\[(\d+)\]/g, (m, n) => {
    const s = sources.find((x) => x.n === +n)
    return s ? `<a href="#/thread/${s.gmail_thread_id}" title="${(s.subject || '').replace(/[<>"]/g, '')}">[${n}]</a>` : m
  })
}

function CatSelect({ id, value, onChange }) {
  return <select id={id} className="sel" value={value || ''} onChange={(e) => onChange(e.target.value)}>
    <option value="">No category</option>{CATS.map((c) => <option key={c}>{c}</option>)}</select>
}

export function Topics({ q }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const [title, setTitle] = useNav('title', q.get('title') || ''); const [query, setQuery] = useNav('query', ''); const [cat, setCat] = useNav('cat', q.get('category') || '')
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(null); const [filter, setFilter] = useNav('filter', q.get('category') || '')
  useEffect(() => { api('/topics').then(setD).catch(setErr) }, [])
  async function learn(e) {
    e.preventDefault(); setBusy(true); setMsg(null)
    try { const r = await post('/topics/learn', { title, query: query.trim(), category: cat, create: true }); go('/topic/' + r.topic.key) }
    catch (x) { setMsg(x.message) } finally { setBusy(false) }
  }
  const cats = d ? [...new Set(d.map((t) => t.category || 'No category'))] : []
  const shown = d ? d.filter((t) => !filter || (t.category || 'No category') === filter) : []
  return <div className="stack">
    <h1 className="h1">Topics</h1>
    <Hint id="topics">A topic gathers every email about one matter: <b>who is involved, the last contact, what is open</b>, and a brief. Give it a category (e.g. Business opportunity) and run the <b>AI wizard</b> on it.</Hint>
    {!d ? <Loading err={err} /> : <>
      {cats.length > 1 && <div className="pills">{['', ...cats].map((c) => <button key={c} className={'pill' + (filter === c ? ' on' : '')} onClick={() => setFilter(c)}>
        {c || 'All'} · {c ? d.filter((t) => (t.category || 'No category') === c).length : d.length}</button>)}</div>}
      {shown.length === 0 ? <div className="empty">No topics yet. Add one below, or use <b>Add to topic</b> on an Insights card.</div>
        : shown.map((t) => <div key={t.key} className="card">
          <div className="between" style={{ alignItems: 'center' }}>
            <button className="subj" onClick={() => go('/topic/' + t.key)}>{t.title}</button>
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
      <div><label className="lbl" htmlFor="tc">Category</label><CatSelect id="tc" value={cat} onChange={setCat} /></div>
      {msg && <div className="err">{msg}</div>}
      <div className="row"><button className="btn" disabled={busy || !title.trim()}>{busy ? 'Reading your mail…' : 'Create topic'}</button><span className="meta">Reads mail only. Never changes Gmail.</span></div>
    </form>
  </div>
}

// A fresh page per topic: open Rename / Change words / Edit boxes (and the topic shown while the next one loads)
// must never carry over to another topic, or Save would change the wrong one.
export function Topic(props) { return <TopicPage key={props.param} {...props} /> }

function TopicPage({ param }) {
  const [t, setT] = useState(null); const [err, setErr] = useState(null); const [busy, setBusy] = useState(false)
  const [editing, setEditing] = useState(false); const [text, setText] = useState('')
  const load = () => api('/topics/' + param).then((x) => { setT(x); setText(x.brief_md) }).catch(setErr)
  useEffect(() => { load() }, [param])
  useTitle(t?.title)
  if (!t) return <Loading err={err} />
  const f = t.facts
  const takeOut = (gid) => post(`/topics/${t.key}/threads`, { gmail_thread_id: gid, remove: true }).then(setT)
  return <div className="stack">
    <div className="between" style={{ flexWrap: 'wrap', gap: 8 }}><div><Rename t={t} onDone={(x) => { setT(x); if (x.key !== param) leaveTo('/topic/' + x.key) }} />
      <Words t={t} onDone={setT} /></div>
      <div className="row"><label className="sr" htmlFor="tcat">Category</label><CatSelect id="tcat" value={t.category} onChange={(c) => put('/topics/' + t.key, { category: c }).then(setT)} />
        <button className="btn2 small danger" onClick={() => confirm(`Delete the topic “${t.title}”? Your emails are not touched.`) && del('/topics/' + t.key).then(() => leaveTo('/topics'))}>Delete topic</button></div></div>
    <Hint id="topic">The <b>facts</b> come straight from your mail. Run the <b>AI wizard</b> for an analysis and a recommendation. Numbers like [3] open the email they come from.</Hint>

    {f ? <div className="card stack">
      <p className="cap">Facts</p>
      <div className="facts">
        <div><div className="k">Last contact</div><div className="v">{fmtDate(f.last_ms)}</div><div className="meta">{f.last_from}</div></div>
        <div><div className="k">Last from them</div><div className="v">{fmtDate(f.last_from_them_ms)}</div></div>
        <div><div className="k">Last from you</div><div className="v">{fmtDate(f.last_from_you_ms)}</div></div>
        <div><div className="k">Started</div><div className="v">{fmtDate(f.first_ms)}</div></div>
        <div><div className="k">Mail</div><div className="v">{f.conversations} conversations · {f.emails} emails</div>{f.open > 0 && <div className="meta">{f.open} waiting on you</div>}</div>
        {f.orgs.length > 0 && <div><div className="k">Organizations</div><div className="v">{f.orgs.join(', ')}</div></div>}
      </div>
      <div><p className="cap">People involved</p>
        <div className="tblwrap"><table className="tbl"><thead><tr><th>Person</th><th>From them</th><th>To them</th><th>Last</th><th></th></tr></thead><tbody>
          {f.people.map((p) => <PersonRow key={p.email} t={t} p={p} onDone={setT} />)}</tbody></table></div>
        {f.hidden_people.length > 0 && <div className="meta" style={{ marginTop: 6 }}>Hidden from this topic: {f.hidden_people.map((p, i) => <span key={p.email}>{i > 0 && ', '}{p.name}{' '}
          <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => post(`/topics/${t.key}/people`, { email: p.email, action: 'show' }).then(setT)}>Show</button></span>)}</div>}</div>
      <div><p className="cap">Conversations</p>
        {f.threads.map((x) => <div key={x.gmail_thread_id} className="item" style={{ alignItems: 'flex-start' }}>
          <span><button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/thread/' + x.gmail_thread_id)}>{x.subject}</button>
            <div className="meta">{fmtDate(x.last_ms)} · {x.last_from} · {x.messages} emails · {x.state}</div><Labels labels={x.labels} /></span>
          <button className="lnk" title="This conversation is not about the topic" onClick={() => takeOut(x.gmail_thread_id)}>Take out</button></div>)}</div>
    </div> : <div className="card meta">No emails in this topic yet. Add words with <b>Change words</b>, or use <b>Add to topic</b> on a Review or Insights card.</div>}

    <Wizard t={t} onDone={setT} />

    <div className="card stack">
      <div className="between" style={{ alignItems: 'center' }}><p className="cap">Brief</p>
        <div className="row">
          <button className="btn2 small" disabled={busy} onClick={async () => { setBusy(true); try { await post('/topics/learn', { key: t.key, title: t.title, query: t.query }); await load() } finally { setBusy(false) } }}>{busy ? 'Learning…' : t.new_emails ? `Learn again (${t.new_emails} new)` : 'Learn again'}</button>
          <button className="btn2 small" onClick={() => setEditing(!editing)}>{editing ? 'Cancel' : 'Edit'}</button></div></div>
      {editing ? <div className="stack"><textarea className="ta" rows={20} value={text} onChange={(e) => setText(e.target.value)} />
        <div><button className="btn" onClick={() => put('/topics/' + t.key, { brief_md: text }).then(() => { setEditing(false); load() })}>Save</button></div></div>
        : <div className="md stack">{!f && t.brief_md && <div className="meta">Written before this topic was emptied.</div>}<div dangerouslySetInnerHTML={{ __html: cited(t.brief_md, JSON.parse(t.sources || '[]')) }} /></div>}
      {t.revisions.length > 0 && <div className="meta">Earlier versions: {t.revisions.map((r) => 'v' + r.version).join(', ')}</div>}
    </div>
    <div><button className="lnk danger" onClick={() => confirm(`Delete the topic “${t.title}”? Your emails are not touched.`) && del('/topics/' + t.key).then(() => leaveTo('/topics'))}>Delete topic</button></div>
  </div>
}

function Rename({ t, onDone }) {
  const [edit, setEdit] = useState(false); const [name, setName] = useState(t.title); const [err, setErr] = useState('')
  if (!edit) return <h1 className="h1">{t.title} <button className="lnk" style={{ fontSize: 14, fontWeight: 400 }} onClick={() => { setName(t.title); setErr(''); setEdit(true) }}>Rename</button></h1>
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
function Wizard({ t, onDone }) {
  const [P, setP] = useState(null); const [key, setKey] = useState(''); const [body, setBody] = useState(''); const [title, setTitle] = useState(''); const [web, setWeb] = useState(false)
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(null); const [open, setOpen] = useState(t.analyses.length === 0)
  useEffect(() => { api('/wizard/prompts').then((d) => { setP(d); const p = d.prompts.find((x) => x.category && x.category === t.category) || d.prompts[0]; if (p) pick(p) }) }, [])
  function pick(p) { setKey(p.key); setBody(p.body); setTitle(p.title); setWeb(!!p.web) }
  const cur = P?.prompts.find((p) => p.key === key)
  async function run() {
    setBusy(true); setMsg(null)
    try { await post(`/topics/${t.key}/analyze`, { prompt_key: key || null, title, body, web }); onDone(await api('/topics/' + t.key)); setOpen(false) }
    catch (e) { setMsg({ error: e.message }) } finally { setBusy(false) }
  }
  async function save(asNew) {
    const k = asNew ? (prompt('Name for the new prompt', title + ' (mine)') || '') : key
    if (!k.trim()) return
    const d = await put('/wizard/prompts/' + encodeURIComponent(asNew ? k : key), { title: asNew ? k : title, body, web, category: cur?.category || t.category || null })
    setP(d); if (asNew) pick(d.prompts[d.prompts.length - 1]); setMsg({ ok: 'Prompt saved.' })
  }
  return <div className="card stack">
    <div className="between" style={{ alignItems: 'center' }}><p className="cap">AI wizard</p>
      <button className="btn2 small" onClick={() => setOpen(!open)}>{open ? 'Close' : 'Analyse with AI'}</button></div>
    {open && P && <div className="stack">
      <div><label className="lbl" htmlFor="wp">Prompt</label>
        <select id="wp" className="sel" value={key} onChange={(e) => pick(P.prompts.find((p) => p.key === e.target.value))}>
          {P.prompts.map((p) => <option key={p.key} value={p.key}>{p.title}{p.category ? ` — ${p.category}` : ''}</option>)}</select></div>
      <div><label className="lbl" htmlFor="wb">What to ask (change it for this run, or save it as yours)</label>
        <textarea id="wb" className="ta" rows={12} value={body} onChange={(e) => setBody(e.target.value)} /></div>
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
      <div className="md" dangerouslySetInnerHTML={{ __html: cited(a.result_md, JSON.parse(a.sources || '[]')) }} />
      <details><summary className="meta" style={{ cursor: 'pointer' }}>Prompt used</summary><div className="body" style={{ whiteSpace: 'pre-wrap' }}>{a.prompt_body}</div></details>
      <button className="lnk danger" onClick={() => confirm('Delete this analysis?') && del(`/topics/${t.key}/analyses/${a.id}`).then(onDone)}>Delete analysis</button>
    </details>)}
  </div>
}

// "Add to topic": pick a topic, or start a new one (with a category) from this conversation.
// With `current` (keys of the topics it is already in) the dialog stays open, so a conversation can go into several topics.
export function AddToTopic({ thread, subject, current, onClose, onDone }) {
  const [list, setList] = useState(null); const [mode, setMode] = useState('pick')
  const [title, setTitle] = useState((subject || '').replace(/^(re|fw|fwd):\s*/i, '')); const [cat, setCat] = useState('Business opportunity')
  const [words, setWords] = useState(''); const [busy, setBusy] = useState(false); const [err, setErr] = useState(null)
  useEffect(() => { api('/topics').then((x) => { setList(x); if (!x.length) setMode('new') }).catch((e) => setErr(e.message)) }, [])
  async function addTo(t) { setBusy(true); setErr(null); try { await post(`/topics/${t.key}/threads`, { gmail_thread_id: thread }); await onDone(t) } catch (e) { setErr(e.message) } finally { setBusy(false) } }
  async function create() {
    setBusy(true); setErr(null)
    try {
      // A name that already exists: add to that topic. Learning it again would replace its words and category.
      const same = (list || await api('/topics')).find((t) => t.title.trim().toLowerCase() === title.trim().toLowerCase())
      if (same) await post(`/topics/${same.key}/threads`, { gmail_thread_id: thread })
      const r = same ? { topic: same } : await post('/topics/learn', { title, query: words, category: cat, threads: [thread] }); await onDone(r.topic)
      if (current) { setList(await api('/topics')); setMode('pick'); setTitle(''); setWords('') } }
    catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  return <div className="overlay" role="dialog" aria-modal="true" aria-label="Add to topic"><div className="modal">
    <h2 className="h2">Add to topic</h2>
    <div className="meta">{subject}</div>
    <div className="pills"><button className={'pill' + (mode === 'pick' ? ' on' : '')} onClick={() => setMode('pick')}>Existing topic</button><button className={'pill' + (mode === 'new' ? ' on' : '')} onClick={() => setMode('new')}>New topic</button></div>
    {mode === 'pick' ? (!list ? <Loading /> : list.length === 0 ? <div className="empty">No topics yet.</div>
      : <div style={{ maxHeight: 320, overflow: 'auto' }}>{list.map((t) => <div key={t.key} className="item"><span>{t.title}{t.category && <span className="tag" style={{ marginLeft: 6 }}>{t.category}</span>}</span>
        {current?.includes(t.key) ? <span className="tag">Added ✓</span> : <button className="btn2 small" disabled={busy} onClick={() => addTo(t)}>Add</button>}</div>)}</div>)
      : <div className="stack">
        <div><label className="lbl" htmlFor="at-t">Topic name</label><input id="at-t" className="inp" value={title} onChange={(e) => setTitle(e.target.value)} /></div>
        <div><label className="lbl" htmlFor="at-c">Category</label><CatSelect id="at-c" value={cat} onChange={setCat} /></div>
        <div><label className="lbl" htmlFor="at-w">Also gather emails with these words (optional)</label><input id="at-w" className="inp" placeholder={'e.g. JMI, "green card", I-140'} value={words} onChange={(e) => setWords(e.target.value)} /></div>
        <div className="meta">Empty = only this conversation. Add more from other cards, or set words on the topic page.</div>
        <div><button className="btn" disabled={busy || !title.trim()} onClick={create}>{busy ? 'Creating…' : 'Create topic'}</button></div></div>}
    {err && <div className="err">{err}</div>}
    <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn2" onClick={onClose}>{current ? 'Done' : 'Close'}</button></div>
  </div></div>
}
