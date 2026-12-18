import React, { useEffect, useId, useRef, useState } from 'react'
import { api, post, patch, del } from './lib.js'
import { Hint } from './App.jsx'
import { Rich } from './Rich.jsx'

// Key facts & links on a person or a company (R195, D93): short lines kept for quick tracking. A link has a one-line
// description; the description is the link text. 📌 on a Claude summary line keeps it here (`keepFact`).
const URL_RE = /https?:\/\/[^\s<>"')\]]+/i
const host = (u) => u.replace(/^https?:\/\/(www\.)?/i, '').replace(/[/?#].*$/, '')
const safe = (u) => (/^https?:\/\//i.test(u || '') ? u : null)
const EVT = 'om-keyfacts'

// Keep a summary line (e.g. "Login URL: https://… (no /web)"): the server takes the link out of it.
export async function keepFact(owner, text) {
  const list = await post('/key-facts', { ...owner, from_text: text })
  window.dispatchEvent(new CustomEvent(EVT, { detail: { key: JSON.stringify(owner), list } }))
  return list
}

export function KeyFacts({ person, org, topic, name }) {
  const owner = person != null ? { person } : org != null ? { org } : { topic }
  const key = JSON.stringify(owner)
  const [list, setList] = useState(null); const [err, setErr] = useState(null)
  const [adding, setAdding] = useState(false); const [edit, setEdit] = useState(null); const [gone, setGone] = useState(null)
  useEffect(() => {
    let live = true
    api('/key-facts?' + new URLSearchParams(owner)).then((v) => live && setList(v)).catch((e) => live && setErr(e.message))
    const on = (e) => e.detail?.key === key && setList(e.detail.list)
    window.addEventListener(EVT, on)
    return () => { live = false; window.removeEventListener(EVT, on) }
  }, [key])
  const run = (pr) => { setErr(null); return pr.then((v) => { setList(v); return v }).catch((e) => { setErr(e.message); throw e }) }
  const remove = (f) => run(del('/key-facts/' + f.id)).then(() => setGone(f)).catch(() => {})
  const undo = () => run(post('/key-facts', { ...owner, text: gone.text, url: gone.url })).then(() => setGone(null)).catch(() => {})
  if (!list) return err ? <div className="card"><p className="cap">Key facts &amp; links</p><div className="err">{err}</div></div> : null
  return <div className="card kf" aria-label="Key facts and links">
    <div className="between"><p className="cap">Key facts &amp; links <Hint id="key-facts">Short things you want at hand for {name || 'them'}: a login address, a dashboard, who to call for support. A link gets a one-line description, which is what you click. 📌 on a line of the Claude summary keeps it here. Used by Write the draft. Nothing here changes Gmail.</Hint></p>
      {!adding && <button className="lnk tight" onClick={() => { setAdding(true); setEdit(null) }}>＋ Add</button>}</div>
    {list.length > 0 && <ul className="kf-list">{list.map((f, i) => edit === f.id
      ? <li key={f.id}><FactForm f={f} onCancel={() => setEdit(null)} onSave={(b) => run(patch('/key-facts/' + f.id, b)).then(() => setEdit(null))} /></li>
      : <li key={f.id} className="kf-row">
        <span className="kf-text">{safe(f.url)
          ? <><a href={f.url} target="_blank" rel="noopener noreferrer">{f.text}</a> <span className="meta">{host(f.url)} ↗</span></>
          : <Rich text={f.text} />}</span>
        <span className="kf-act">
          {safe(f.url) && <button className="lnk tight" title="Copy the link" aria-label={'Copy the link: ' + f.text} onClick={(e) => { navigator.clipboard?.writeText(f.url); e.currentTarget.textContent = '✓' }}>⧉</button>}
          <button className="lnk tight" title="Up" aria-label={'Move up: ' + f.text} disabled={i === 0} onClick={() => run(patch('/key-facts/' + f.id, { move: -1 }))}>↑</button>
          <button className="lnk tight" title="Edit" aria-label={'Edit: ' + f.text} onClick={() => { setEdit(f.id); setAdding(false) }}>✎</button>
          <button className="lnk tight" title="Remove" aria-label={'Remove: ' + f.text} onClick={() => remove(f)}>✕</button></span></li>)}</ul>}
    {!list.length && !adding && <div className="meta">Nothing kept yet. ＋ Add a fact or a link, or 📌 a line of the summary.</div>}
    {adding && <FactForm onCancel={() => setAdding(false)} onSave={(b) => run(post('/key-facts', { ...owner, ...b })).then(() => setAdding(false))} />}
    {gone && <div className="meta" role="status">Removed “{gone.text}” · <button className="lnk tight" onClick={undo}>Undo</button></div>}
    {err && <div className="err">{err}</div>}
  </div>
}

// One line: the fact (or what the link is) + an optional link. A link pasted into the first box moves to the link box.
function FactForm({ f, onSave, onCancel }) {
  const [text, setText] = useState(f?.text || ''); const [url, setUrl] = useState(f?.url || '')
  const [busy, setBusy] = useState(false)
  const first = useRef(null); const uid = useId()
  useEffect(() => { first.current?.focus() }, [])
  const onText = (v) => {
    const m = !url && v.match(URL_RE)
    if (m) {
      setUrl(m[0].replace(/[.,;:]$/, ''))
      setText(v.replace(m[0], ' ').replace(/\s+/g, ' ').replace(/\s*[:\-–—]\s*$/, '').trim())
    } else setText(v)
  }
  const needDesc = url.trim() && !text.trim()
  const save = (e) => {
    e.preventDefault()
    if (needDesc) { first.current?.focus(); return }
    if (!text.trim()) return
    setBusy(true)
    onSave({ text: text.trim(), url: url.trim() || null }).catch(() => {}).finally(() => setBusy(false))
  }
  return <form className="kf-form" onSubmit={save} onKeyDown={(e) => e.key === 'Escape' && onCancel()}>
    <label className="sr" htmlFor={uid + "t"}>Fact, or what the link is</label>
    <input id={uid + "t"} ref={first} className="inp" maxLength={300} value={text} onChange={(e) => onText(e.target.value)}
      placeholder={url ? 'What is this link? (one line, e.g. Trace dashboard)' : 'A fact, e.g. Support: Prashant Shukla, or paste a link'} />
    <label className="sr" htmlFor={uid + "u"}>Link (optional)</label>
    <input id={uid + "u"} className="inp" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="Link (optional) https://…" inputMode="url" />
    {needDesc && <div className="meta" role="status">Add a short description of the link (one line).</div>}
    <div className="row"><button className="btn small" disabled={busy || !text.trim()}>{f ? 'Save' : 'Add'}</button>
      <button type="button" className="lnk" onClick={onCancel}>Cancel</button></div>
  </form>
}

// 📌 next to a line of a Claude summary: keeps it in Key facts & links.
export function KeepPin({ owner, text }) {
  const [done, setDone] = useState(false)
  return <button type="button" className={'kf-pin' + (done ? ' on' : '')} title={done ? 'Kept in Key facts & links' : 'Keep in Key facts & links'}
    aria-label={done ? 'Kept in Key facts and links' : 'Keep in Key facts and links'}
    onClick={() => !done && keepFact(owner, text).then(() => setDone(true)).catch(() => {})}>{done ? '✓' : '📌'}</button>
}

// Keep several lines at once ({text, url}), e.g. ticked in Pick key facts (R202). Returns the new list.
export async function addFacts(owner, lines) {
  let list = null
  for (const l of lines) list = await post('/key-facts', { ...owner, text: l.text, url: l.url || null })
  if (list) window.dispatchEvent(new CustomEvent(EVT, { detail: { key: JSON.stringify(owner), list } }))
  return list
}
