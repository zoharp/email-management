import React, { useEffect, useRef, useState } from 'react'
import { api, post, patch } from './lib.js'

// Data sources (R214, D102): web links kept in a library with a name and a description, found again by search and put
// into an email. Saved from any link found in mail (＋ Source) or typed on the Data sources screen (#/sources).

export const urlKey = (u) => (u || '').trim().toLowerCase().replace(/\/+$/, '')

// Which links are kept already: one map for every Links row, reloaded on 'om-sources'
let keys = null; let loading = null; const subs = new Set()
const loadKeys = () => (loading ||= api('/data-sources/keys').then((k) => { keys = k; subs.forEach((f) => f(k)) }).catch(() => {}).finally(() => { loading = null }))
export const sourcesChanged = () => { loadKeys(); window.dispatchEvent(new Event('om-sources')) }
function useKeys() {
  const [k, setK] = useState(keys)
  useEffect(() => { subs.add(setK); if (!keys) loadKeys(); return () => { subs.delete(setK) } }, [])
  return k || {}
}

// After a save: Claude's search description in the background (only under the daily limit, no key = nothing)
export const describeLater = (id) => post('/data-sources/' + id + '/describe', { auto: true }).then(sourcesChanged).catch(() => {})

// Save a link as a data source (new or kept already): name + description, both editable later
export function SaveSource({ url, label, gid, onClose }) {
  const [old, setOld] = useState(undefined)
  const [name, setName] = useState(label || ''); const [desc, setDesc] = useState('')
  const [busy, setBusy] = useState(false); const [err, setErr] = useState(null)
  const id = useKeys()[urlKey(url)]
  useEffect(() => {
    if (!id) { setOld(null); return }
    api('/data-sources/' + id).then((s) => { setOld(s); setName(s.name); setDesc(s.description) }).catch(() => setOld(null))
  }, [id])
  async function save() {
    setBusy(true); setErr(null)
    try {
      const s = old ? await patch('/data-sources/' + old.id, { name, description: desc })
        : await post('/data-sources', { url, name, description: desc, gmail_thread_id: gid || null })
      sourcesChanged(); if (!old || !s.ai_description) describeLater(s.id); onClose(s)
    } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  return <div className="overlay" role="dialog" aria-modal="true" aria-label="Save as a data source" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
    <div className="modal ds-save">
      <h2 className="h2">{old ? 'Data source' : 'Save as a data source'}</h2>
      <div className="meta" style={{ overflowWrap: 'anywhere' }}>{url}</div>
      <label className="lbl" htmlFor="ds-name">Name</label>
      <input id="ds-name" className="inp" autoFocus value={name} maxLength={120} placeholder="e.g. Validation guide for customers" onChange={(e) => setName(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter') save() }} />
      <label className="lbl" htmlFor="ds-desc">Description</label>
      <textarea id="ds-desc" className="ta" rows={3} maxLength={1000} value={desc} placeholder="What it is and when to send it (optional)" onChange={(e) => setDesc(e.target.value)} />
      {old?.ai_description && <div className="meta"><b>AI search description:</b> {old.ai_description}</div>}
      {!old && <div className="meta">After you save, Claude adds a short search description (a tiny Haiku call, under your daily limit). The link itself is never opened.</div>}
      {err && <div className="err">{err}</div>}
      <div className="row" style={{ justifyContent: 'flex-end' }}>
        <button className="btn2" disabled={busy} onClick={() => onClose()}>Cancel</button>
        <button className="btn" disabled={busy || old === undefined} onClick={save}>{busy ? 'Saving…' : 'Save'}</button></div>
    </div></div>
}

// On a Links row: ＋ Source, or ✓ Source when the link is kept already (click = edit it)
export function SourceMark({ url, label, gid }) {
  const kept = !!useKeys()[urlKey(url)]; const [open, setOpen] = useState(false)
  return <>
    <button type="button" className={'ds-mark' + (kept ? ' on' : '')} title={kept ? 'Kept as a data source: edit it' : 'Save this link as a data source'}
      aria-label={kept ? 'Data source: edit' : 'Save as a data source'} onClick={() => setOpen(true)}>{kept ? '✓ Source' : '＋ Source'}</button>
    {open && <SaveSource url={url} label={label} gid={gid} onClose={() => setOpen(false)} />}</>
}

// One search result
export function SourceLine({ s, children }) {
  return <div className="ds-line">
    <div className="between" style={{ gap: 8, alignItems: 'flex-start' }}>
      <div style={{ minWidth: 0 }}>
        <a href={s.url} target="_blank" rel="noopener noreferrer" className="ds-name" title={s.url}>{s.name}</a>
        <span className="lk-host"> {s.host}</span>{s.near && <span className="ds-near">in this conversation</span>}
        {s.description && <div className="txt">{s.description}</div>}
        {s.ai_description && <div className="meta">✨ {s.ai_description}</div>}
        {s.used_count > 0 && <div className="meta">Put in {s.used_count} email{s.used_count > 1 ? 's' : ''}</div>}</div>
      <div className="row" style={{ gap: 6, flexWrap: 'nowrap' }}>{children}</div></div></div>
}

// Search the library and pick one: from the reply box (gid = the conversation)
export function SourcePicker({ gid, onPick, onClose }) {
  const [q, setQ] = useState(''); const [d, setD] = useState(null); const [err, setErr] = useState(null); const seq = useRef(0)
  useEffect(() => {
    const n = ++seq.current
    const t = setTimeout(() => api('/data-sources?q=' + encodeURIComponent(q) + (gid ? '&gid=' + encodeURIComponent(gid) : '') + '&limit=30')
      .then((v) => n === seq.current && setD(v)).catch((e) => setErr(e.message)), q ? 180 : 0)
    return () => clearTimeout(t)
  }, [q, gid])
  useEffect(() => { const k = (e) => e.key === 'Escape' && onClose(); window.addEventListener('keydown', k); return () => window.removeEventListener('keydown', k) }, [])
  return <div className="overlay" role="dialog" aria-modal="true" aria-label="Add a data source" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
    <div className="modal ds-picker">
      <div className="between"><h2 className="h2">Add a data source</h2><button className="lnk" onClick={onClose} aria-label="Close">✕</button></div>
      <input className="inp" autoFocus value={q} aria-label="Search data sources" placeholder="Search by name, description, words, address…" onChange={(e) => setQ(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter' && d?.sources?.[0]) onPick(d.sources[0]) }} />
      {err && <div className="err">{err}</div>}
      {!d ? <div className="meta">Reading…</div>
        : !d.total ? <div className="empty">No data sources yet. Save one with <b>＋ Source</b> next to a link in a conversation summary or on a company page, or on <a href="#/sources">Data sources</a>.</div>
          : !d.sources.length ? <div className="empty">Nothing matches “{q}”.</div>
            : <div className="ds-list">{!q && gid && d.sources.some((s) => s.near) && <div className="meta">This conversation’s sources first, then the most used.</div>}
              {d.sources.map((s) => <SourceLine key={s.id} s={s}><button className="btn2" onClick={() => onPick(s)}>Add</button></SourceLine>)}</div>}
    </div></div>
}

// The tag in the reply box: opens the picker; the chosen link goes into the text at the cursor
export function SourceTag({ gid, onPick, disabled }) {
  const [open, setOpen] = useState(false)
  return <>
    <button type="button" className="tag ds-tag" disabled={disabled} onClick={() => setOpen(true)} title="Search your data sources and add a link to this email">🔗 Data source</button>
    {open && <SourcePicker gid={gid} onClose={() => setOpen(false)} onPick={(s) => {
      setOpen(false); onPick(s); post('/data-sources/' + s.id + '/use', { gmail_thread_id: gid || null }).then(sourcesChanged).catch(() => {})
    }} />}</>
}

// The text a data source becomes in an email: "Name: https://…"
export const sourceText = (s) => `${s.name}: ${s.url}`

// Put text into a textarea's value on its own line: at the cursor once the user has clicked or typed in it
// (`data-touched`), else in the empty lines of the starter ("Hi Dana,\n\n\n\nBest,") or at the end
export const touch = (e) => { e.currentTarget.dataset.touched = '1' }
export function insertAt(el, value, text) {
  const blank = value.indexOf('\n\n\n')
  const at = el?.dataset.touched && el.selectionStart != null ? el.selectionStart : blank >= 0 ? blank + 2 : value.length
  const before = value.slice(0, at); const after = value.slice(at)
  const pre = before && !before.endsWith('\n') ? '\n' : ''; const post_ = after && !after.startsWith('\n') ? '\n' : ''
  return { value: before + pre + text + post_ + after, cursor: (before + pre + text).length }
}
