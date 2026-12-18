import React, { useEffect, useRef, useState } from 'react'
import { api } from './lib.js'

// Top search box with autocomplete (R238): after from: / to: type a name or address, after customer: / account: a
// company name or its email domain; pick with ↑ ↓ Enter / Tab (or click) and the address / domain is put in.
const FIELD = /(?:^|\s)(from|to|customer|account):(\S*)$/i

export default function SearchBox({ q, setQ, onSubmit }) {
  const ref = useRef(null)
  const [hits, setHits] = useState([]); const [sel, setSel] = useState(0); const [open, setOpen] = useState(false)
  const [caret, setCaret] = useState(0)
  const m = open ? FIELD.exec(q.slice(0, caret)) : null
  const field = m && m[1].toLowerCase(); const part = m ? m[2] : ''
  useEffect(() => {
    if (!field) { setHits([]); return }
    let stop = false
    const t = setTimeout(() => api(`/search/suggest?field=${field}&q=${encodeURIComponent(part)}`)
      .then((r) => { if (!stop) { setHits(r || []); setSel(0) } }).catch(() => {}), 120)
    return () => { stop = true; clearTimeout(t) }
  }, [field, part])
  const shown = field ? hits : []
  function pick(h) {
    const before = q.slice(0, caret), after = q.slice(caret)
    const start = before.length - part.length
    const head = before.slice(0, start) + h.value + ' '
    setQ(head + after.replace(/^\S*\s?/, '')); setHits([])
    requestAnimationFrame(() => { const el = ref.current; if (el) { el.focus(); el.setSelectionRange(head.length, head.length); setCaret(head.length) } })
  }
  function onKeyDown(e) {
    if (!shown.length) return
    if (e.key === 'ArrowDown') { e.preventDefault(); setSel((sel + 1) % shown.length) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setSel((sel - 1 + shown.length) % shown.length) }
    else if (e.key === 'Enter' || e.key === 'Tab') { e.preventDefault(); pick(shown[sel] || shown[0]) }
    else if (e.key === 'Escape') { e.preventDefault(); setOpen(false) }
  }
  const track = (e) => setCaret(e.target.selectionStart ?? e.target.value.length)
  return <form className="searchbox" role="search" style={{ position: 'relative' }} onSubmit={(e) => { e.preventDefault(); setOpen(false); onSubmit() }}>
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#6B6580" strokeWidth="2" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></svg>
    <label className="sr" htmlFor="gq">Search mail</label>
    <input id="gq" ref={ref} value={q} autoComplete="off" enterKeyHint="search"
      placeholder="Search all mail — words, a question, from:, to:, customer:"
      onChange={(e) => { setQ(e.target.value); track(e); setOpen(true) }} onKeyDown={onKeyDown} onKeyUp={track} onClick={track}
      onFocus={() => setOpen(true)} onBlur={() => setOpen(false)}
      role="combobox" aria-expanded={shown.length > 0} aria-controls="gq-list" aria-autocomplete="list" />
    {shown.length > 0 && <div className="mention" id="gq-list" role="listbox" aria-label={field === 'customer' || field === 'account' ? 'Companies' : 'People'}>
      {shown.map((h, i) => <button key={h.value + i} type="button" role="option" aria-selected={i === sel} className={i === sel ? 'on' : ''}
        onMouseDown={(e) => { e.preventDefault(); pick(h) }}><b>{h.label}</b> <span className="meta">{h.meta}</span></button>)}
    </div>}
  </form>
}
