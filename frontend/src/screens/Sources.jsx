import React, { useEffect, useRef, useState } from 'react'
import { api, post, patch, del, fmtDate } from '../lib.js'
import { go, Hint } from '../App.jsx'
import { useNav } from '../nav.jsx'
import { SourceLine, sourcesChanged, describeLater } from '../DataSources.jsx'

// Data sources (R214, D102): the library of links. Search, add by hand, edit, ask Claude for a search description, remove.
function Edit({ s, onDone }) {
  const [name, setName] = useState(s.name); const [desc, setDesc] = useState(s.description); const [url, setUrl] = useState(s.url)
  const [busy, setBusy] = useState(false); const [err, setErr] = useState(null)
  async function save() {
    setBusy(true); setErr(null)
    try { const n = await patch('/data-sources/' + s.id, { name, description: desc, url }); sourcesChanged(); if (!n.ai_description) describeLater(n.id); onDone(n) }
    catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  return <div className="stack ds-edit" style={{ gap: 6 }}>
    <input className="inp" aria-label="Name" value={name} maxLength={120} onChange={(e) => setName(e.target.value)} />
    <input className="inp" aria-label="Link" value={url} onChange={(e) => setUrl(e.target.value)} />
    <textarea className="ta" rows={3} aria-label="Description" value={desc} maxLength={1000} placeholder="What it is and when to send it" onChange={(e) => setDesc(e.target.value)} />
    {err && <div className="err">{err}</div>}
    <div className="row"><button className="btn" disabled={busy} onClick={save}>Save</button><button className="btn2" disabled={busy} onClick={() => onDone(null)}>Cancel</button></div></div>
}

function Item({ s, onChange }) {
  const [edit, setEdit] = useState(false); const [busy, setBusy] = useState(false); const [err, setErr] = useState(null); const [open, setOpen] = useState(false)
  const [uses, setUses] = useState(null)
  async function describe() {
    setBusy(true); setErr(null)
    try { await post('/data-sources/' + s.id + '/describe', {}); sourcesChanged(); onChange() } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  async function remove() {
    if (!window.confirm(`Remove the data source “${s.name}”? The link stays in your mail.`)) return
    await del('/data-sources/' + s.id).catch((e) => setErr(e.message)); sourcesChanged(); onChange()
  }
  const showUses = () => { setOpen(!open); if (!uses) api('/data-sources/' + s.id).then((d) => setUses(d.uses)).catch(() => setUses([])) }
  if (edit) return <div className="card"><Edit s={s} onDone={(n) => { setEdit(false); if (n) onChange() }} /></div>
  return <div className="card">
    <SourceLine s={s}>
      <button className="btn2" onClick={() => setEdit(true)}>Edit</button>
      <button className="btn2" disabled={busy} onClick={describe} title="Ask Claude for a short search description + keywords (a tiny Haiku call)">{busy ? 'Writing…' : s.ai_description ? '✨ Again' : '✨ Describe'}</button>
      <button className="lnk" aria-label={'Remove ' + s.name} title="Remove" onClick={remove}>🗑</button>
    </SourceLine>
    {s.ai_keywords?.length > 0 && <div className="ds-kw">{s.ai_keywords.map((k) => <span key={k} className="tag">{k}</span>)}</div>}
    <div className="meta">Saved {fmtDate(Date.parse(s.created_at.replace(' ', 'T') + 'Z'))}
      {s.found_gid && <> from <button className="lnk tight" onClick={() => go('/thread/' + s.found_gid)}>{s.found_subject || 'a conversation'}</button></>}
      {s.used_count > 0 && <> · <button className="lnk tight" onClick={showUses}>{open ? 'Hide where it was used' : 'Where it was used'}</button></>}</div>
    {s.context && <div className="meta ds-ctx">“{s.context}”</div>}
    {open && <ul className="ds-uses">{!uses ? <li className="meta">Reading…</li> : uses.map((u, i) => <li key={i} className="meta">
      {fmtDate(Date.parse(u.used_at.replace(' ', 'T') + 'Z'))} · {u.gmail_thread_id && u.subject ? <button className="lnk tight" onClick={() => go('/thread/' + u.gmail_thread_id)}>{u.subject}</button> : 'an email'}</li>)}</ul>}
    {err && <div className="err">{err}</div>}
  </div>
}

function AddBox({ onAdded }) {
  const [url, setUrl] = useState(''); const [name, setName] = useState(''); const [desc, setDesc] = useState('')
  const [busy, setBusy] = useState(false); const [err, setErr] = useState(null)
  async function add() {
    setBusy(true); setErr(null)
    try { const s = await post('/data-sources', { url, name, description: desc }); sourcesChanged(); describeLater(s.id); setUrl(''); setName(''); setDesc(''); onAdded() }
    catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  return <div className="card stack" style={{ gap: 6 }}>
    <p className="cap">＋ Add a data source</p>
    <input className="inp" aria-label="Link" value={url} placeholder="https://…" onChange={(e) => setUrl(e.target.value)} />
    <input className="inp" aria-label="Name" value={name} maxLength={120} placeholder="Name, e.g. Price list 2027" onChange={(e) => setName(e.target.value)} />
    <textarea className="ta" rows={2} aria-label="Description" value={desc} maxLength={1000} placeholder="What it is and when to send it (optional)" onChange={(e) => setDesc(e.target.value)} />
    {err && <div className="err">{err}</div>}
    <div><button className="btn" disabled={busy || !url.trim()} onClick={add}>{busy ? 'Saving…' : 'Save'}</button></div></div>
}

export default function Sources() {
  const [q, setQ] = useNav('q', ''); const [d, setD] = useState(null); const [err, setErr] = useState(null); const [adding, setAdding] = useState(false)
  const seq = useRef(0)
  const load = () => { const n = ++seq.current; return api('/data-sources?limit=500&q=' + encodeURIComponent(q)).then((v) => n === seq.current && setD(v)).catch((e) => setErr(e.message)) }
  useEffect(() => { const t = setTimeout(load, q ? 180 : 0); return () => clearTimeout(t) }, [q])
  useEffect(() => { window.addEventListener('om-sources', load); return () => window.removeEventListener('om-sources', load) }, [q])
  return <div className="stack">
    <div className="between"><h1 className="h1">Data sources <Hint id="sources">
      <span className="hp">Links you keep to send again: guides, portals, price lists, videos. Each has a name and your description; Claude adds a short search description so a few words find it (the link itself is never opened).</span>
      <span className="hp">Save one with <b>＋ Source</b> next to any link in a conversation summary or on a company or person page, or add it here. In a reply or forward, <b>🔗 Data source</b> finds it and puts the link in the email.</span></Hint></h1>
      <button className="btn2" onClick={() => setAdding(!adding)}>{adding ? 'Close' : '＋ Add'}</button></div>
    {adding && <AddBox onAdded={() => { setAdding(false); load() }} />}
    <input className="inp" value={q} aria-label="Search data sources" placeholder="Search by name, description, words, address…" onChange={(e) => setQ(e.target.value)} />
    {err && <div className="err">{err}</div>}
    {!d ? <div className="meta">Reading…</div>
      : !d.total ? <div className="empty">No data sources yet. Click <b>＋ Source</b> next to a link in a conversation summary (Links), or <b>＋ Add</b> above.</div>
        : !d.sources.length ? <div className="empty">Nothing matches “{q}”.</div>
          : <><div className="meta">{q ? `${d.matched} of ${d.total}` : `${d.total} data source${d.total > 1 ? 's' : ''}, most used first`}</div>
            {d.sources.map((s) => <Item key={s.id + ':' + s.updated_at} s={s} onChange={load} />)}</>}
  </div>
}
