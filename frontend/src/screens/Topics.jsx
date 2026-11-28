import React, { useEffect, useState } from 'react'
import { api, post, put, md } from '../lib.js'
import { go, Hint, Loading } from '../App.jsx'

export function Topics({ q }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const [title, setTitle] = useState(q.get('title') || ''); const [query, setQuery] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(null)
  const load = () => api('/topics').then(setD).catch(setErr)
  useEffect(() => { load() }, [])
  async function learn(e) {
    e.preventDefault(); setBusy(true); setMsg(null)
    try { const r = await post('/topics/learn', { title, query: query || title }); go('/topic/' + r.topic.key) }
    catch (x) { setMsg(x.message) } finally { setBusy(false) }
  }
  return <div className="stack">
    <h1 className="h1">Learned topics</h1>
    <Hint id="topics">Ask the app to <b>learn a topic</b>. It reads all related mail and writes a brief: where it stands, decisions, open issues, promises, people, timeline. Every point links to its emails.</Hint>
    <form className="card stack" onSubmit={learn}>
      <div><label className="lbl" htmlFor="tt">Topic</label><input id="tt" className="inp" placeholder="e.g. Meridian 6.0.2 validation" value={title} onChange={(e) => setTitle(e.target.value)} /></div>
      <div><label className="lbl" htmlFor="tq">What to look for (optional)</label><input id="tq" className="inp" placeholder="words, account:Meridian, from:Susan" value={query} onChange={(e) => setQuery(e.target.value)} /></div>
      {msg && <div className="err">{msg}</div>}
      <div className="row"><button className="btn" disabled={busy || !title.trim()}>{busy ? 'Reading your mail…' : 'Learn'}</button><span className="meta">Reads mail only. Never changes Gmail.</span></div>
    </form>
    {!d ? <Loading err={err} /> : d.length === 0 ? <div className="empty">No topics yet.</div> : d.map((t) => <div key={t.key} className="card between" style={{ alignItems: 'center' }}>
      <div><button className="subj" onClick={() => go('/topic/' + t.key)}>{t.title}</button><div className="meta">Learned {t.learned_at?.slice(0, 10)} · v{t.version} · {t.engine}</div></div>
      {t.new_emails > 0 && <span className="tag warn">{t.new_emails} new emails</span>}</div>)}
  </div>
}

export function Topic({ param }) {
  const [t, setT] = useState(null); const [err, setErr] = useState(null); const [busy, setBusy] = useState(false); const [editing, setEditing] = useState(false); const [text, setText] = useState('')
  const load = () => api('/topics/' + param).then((x) => { setT(x); setText(x.brief_md) }).catch(setErr)
  useEffect(() => { load() }, [param])
  if (!t) return <Loading err={err} />
  const sources = JSON.parse(t.sources || '[]')
  const html = md(t.brief_md).replace(/\[(\d+)\]/g, (m, n) => { const s = sources.find((x) => x.n === +n); return s ? `<a href="#/thread/${s.gmail_thread_id}" title="${s.subject.replace(/"/g, '')}">[${n}]</a>` : m })
  return <div className="stack">
    <button className="lnk" onClick={() => go('/topics')}>← All topics</button>
    <div className="between"><div><h1 className="h1">{t.title}</h1><div className="meta">v{t.version} · {t.engine} · learned {t.learned_at?.slice(0, 10)} · looks for “{t.query}”</div></div>
      <div className="row">
        <button className="btn" disabled={busy} onClick={async () => { setBusy(true); try { await post('/topics/learn', { title: t.title, query: t.query }); await load() } finally { setBusy(false) } }}>{busy ? 'Learning…' : t.new_emails ? `Learn again (${t.new_emails} new)` : 'Learn again'}</button>
        <button className="btn2" onClick={() => setEditing(!editing)}>{editing ? 'Cancel' : 'Edit'}</button></div></div>
    <Hint id="topic">Numbers like [3] open the email they come from. Edit the brief to correct it; every version is kept.</Hint>
    {editing ? <div className="stack"><textarea className="ta" rows={20} value={text} onChange={(e) => setText(e.target.value)} />
      <div><button className="btn" onClick={() => put('/topics/' + t.key, { brief_md: text }).then(() => { setEditing(false); load() })}>Save</button></div></div>
      : <div className="card md" dangerouslySetInnerHTML={{ __html: html }} />}
    {t.revisions.length > 0 && <div className="meta">Earlier versions: {t.revisions.map((r) => 'v' + r.version).join(', ')}</div>}
  </div>
}
