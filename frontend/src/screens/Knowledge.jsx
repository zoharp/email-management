import React, { useEffect, useState } from 'react'
import { api, post, put, del, md } from '../lib.js'
import { useTitle } from '../nav.jsx'
import { go, Hint, Loading } from '../App.jsx'

const esc = (s) => String(s || '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]))

// [n] -> link to the email / web page it came from; files show their path on hover.
function cite(html, sources) {
  return html.replace(/\[(\d+)\]/g, (m, n) => {
    const s = sources.find((x) => x.n === +n)
    if (!s) return m
    if (s.kind === 'email') return `<a href="#/thread/${esc(s.gmail_thread_id)}" title="${esc(s.title)}">[${n}]</a>`
    if (s.kind === 'web') return `<a href="${esc(s.location)}" target="_blank" rel="noopener" title="${esc(s.title)}">[${n}]</a>`
    return `<span class="cite" title="${esc(s.kind === 'notes' ? 'Your notes' : s.location)}">[${n}]</span>`
  })
}

export default function Knowledge({ param }) {
  const [t, setT] = useState(null); const [err, setErr] = useState(null); const [msg, setMsg] = useState(null)
  const [notes, setNotes] = useState(''); const [aliases, setAliases] = useState(''); const [loc, setLoc] = useState(''); const [only, setOnly] = useState(true)
  const [busy, setBusy] = useState(null); const [editing, setEditing] = useState(false); const [page, setPage] = useState('')
  const apply = (x) => { setT(x); setNotes(x.body_md || ''); setAliases(x.aliases || ''); setPage(x.page_md || '') }
  const load = () => api('/knowledge/' + encodeURIComponent(param)).then(apply).catch(setErr)
  useEffect(() => { load() }, [param])
  useTitle(t?.term)
  if (!t) return <Loading err={err} />
  const sources = JSON.parse(t.page_sources || '[]')
  const run = async (what, fn) => { setBusy(what); setMsg(null); try { await fn() } catch (e) { setMsg({ error: e.message }) } finally { setBusy(null) } }

  const saveNotes = () => run('notes', async () => { await post('/teach', { term: t.term, body_md: notes, aliases }); await load(); setMsg({ ok: 'Notes saved.' }) })
  const addSource = (e) => { e.preventDefault(); run('add', async () => { apply(await post(`/knowledge/${t.key}/sources`, { location: loc, only_matching: only })); setLoc('') }) }
  const learn = () => run('learn', async () => {
    if (notes !== (t.body_md || '') && notes.trim()) await post('/teach', { term: t.term, body_md: notes, aliases })
    const x = await post(`/knowledge/${t.key}/learn`, {}); apply(x); if (x.warning) setMsg({ error: x.warning })
  })
  const read = t.sources.filter((s) => !s.error).length

  return <div className="stack">
    <div className="between"><div><h1 className="h1">{t.term}</h1>
      <div className="meta">Knowledge page{t.page_version ? ` v${t.page_version} · ${t.page_engine} · ${t.page_at?.slice(0, 10)}` : ' — not written yet'}</div></div>
      <div className="row"><button className="btn" disabled={!!busy} onClick={learn}>{busy === 'learn' ? 'Reading and writing…' : t.page_md ? 'Learn again' : 'Write the knowledge page'}</button></div></div>
    <Hint id="knowledge">Teach from <b>your notes</b> plus <b>sources</b>: local files, folders and web pages. The AI writes a page that explains it; every point links to where it came from. Your notes win.</Hint>
    {msg?.error && <div className="err">{msg.error}</div>}{msg?.ok && <div className="ok">{msg.ok}</div>}

    <div className="cols">
      <div className="wide stack">
        {editing ? <div className="stack"><textarea className="ta" rows={22} value={page} onChange={(e) => setPage(e.target.value)} aria-label="Knowledge page" />
          <div className="row"><button className="btn" onClick={() => run('page', async () => { apply(await put(`/knowledge/${t.key}/page`, { page_md: page })); setEditing(false) })}>Save</button>
            <button className="btn2" onClick={() => { setEditing(false); setPage(t.page_md || '') }}>Cancel</button></div></div>
          : t.page_md ? <div className="card stack">
            <div className="md" dangerouslySetInnerHTML={{ __html: cite(md(t.page_md), sources) }} />
            <div className="row"><button className="btn2" onClick={() => setEditing(true)}>Edit page</button>
              {t.page_revisions.length > 0 && <span className="meta">Earlier versions: {t.page_revisions.map((r) => 'v' + r.version).join(', ')}</span>}</div></div>
          : <div className="empty">No page yet. Write your notes, add sources, then <b>Write the knowledge page</b>.</div>}
      </div>

      <div className="narrow stack">
        <div className="card stack">
          <p className="cap">Your notes</p>
          <textarea className="ta" rows={8} value={notes} onChange={(e) => setNotes(e.target.value)} aria-label="Your notes"
            placeholder="What it is, in your words. The AI trusts this most. e.g. Ask Paul is our AI regulatory assistant… Rami sells it… Free for now." />
          <div><label className="lbl" htmlFor="kn-aliases">Also called</label>
            <input id="kn-aliases" className="inp" value={aliases} onChange={(e) => setAliases(e.target.value)} placeholder="other names, comma-separated" /></div>
          <div><button className="btn2" disabled={!!busy || !notes.trim()} onClick={saveNotes}>Save notes</button></div>
        </div>

        <div className="card stack">
          <p className="cap">Sources · {read} read</p>
          <form className="stack" onSubmit={addSource}>
            <input className="inp" value={loc} onChange={(e) => setLoc(e.target.value)} aria-label="Folder, file or web address"
              placeholder="C:\…\marketing\landing  or  https://…" />
            <label className="row meta" style={{ gap: 6 }}><input type="checkbox" checked={only} onChange={(e) => setOnly(e.target.checked)} />
              For a folder: only files that mention “{t.term}”</label>
            <div><button className="btn2" disabled={!!busy || !loc.trim()}>{busy === 'add' ? 'Reading…' : 'Add source'}</button></div>
          </form>
          <div className="meta">HTML, Markdown, text, Word, PowerPoint, PDF and web pages. Read only — the app never changes them.</div>
          {t.sources.length === 0 ? <div className="empty">No sources yet.</div> : t.sources.map((s) => <div key={s.id} className="item" style={{ alignItems: 'flex-start' }}>
            <span style={{ minWidth: 0 }}><span className="tag" style={{ marginRight: 6 }}>{s.kind === 'url' ? 'Web' : 'File'}</span><b style={{ fontWeight: 600 }}>{s.title}</b>
              <div className="meta" style={{ wordBreak: 'break-all' }}>{s.location}</div>
              {s.error ? <div className="err" style={{ padding: '2px 6px', marginTop: 2 }}>{s.error}</div> : <div className="meta">{Math.round(s.chars / 100) / 10}k characters · read {s.fetched_at?.slice(0, 10)}</div>}</span>
            <button className="lnk danger" onClick={() => run('del', async () => apply(await del(`/knowledge/${t.key}/sources/${s.id}`)))}>Remove</button></div>)}
        </div>
        <div className="card meta">Recent emails that name “{t.term}” are added automatically, for where it stands today.</div>
      </div>
    </div>
  </div>
}
