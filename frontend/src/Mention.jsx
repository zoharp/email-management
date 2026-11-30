import React, { useEffect, useRef, useState } from 'react'
import { api } from './lib.js'

// Textarea with @-mentions: type "@" + a few letters → pick a person (name or email from People).
// Enter / Tab / click inserts "Name <email>", Esc closes, ↑↓ move. Local People search only (no AI call).
export function MentionArea({ value, onChange, ...rest }) {
  const ref = useRef(null)
  const [q, setQ] = useState(null) // { at, text } while typing a mention
  const [hits, setHits] = useState([]); const [sel, setSel] = useState(0)

  function track(el) {
    const upto = el.value.slice(0, el.selectionStart)
    const m = /(^|[\s(,;])@([^\s@<>]{0,40})$/.exec(upto)
    setQ(m ? { at: upto.length - m[2].length - 1, text: m[2] } : null)
  }

  useEffect(() => {
    if (!q) { setHits([]); return }
    let stop = false
    const t = setTimeout(() => api('/people?limit=8' + (q.text ? '&q=' + encodeURIComponent(q.text) : ''))
      .then((r) => { if (!stop) { setHits(r || []); setSel(0) } }).catch(() => {}), 120)
    return () => { stop = true; clearTimeout(t) }
  }, [q?.text, q?.at])

  function pick(p) {
    const el = ref.current; const end = el.selectionStart
    const label = p.name && p.name !== p.email ? `${p.name} <${p.email}>` : p.email
    const next = value.slice(0, q.at) + '@' + label + ' ' + value.slice(end)
    onChange({ target: { value: next } })
    setQ(null)
    const pos = q.at + label.length + 2
    requestAnimationFrame(() => { el.focus(); el.setSelectionRange(pos, pos) })
  }

  function onKeyDown(e) {
    if (q && hits.length) {
      if (e.key === 'ArrowDown') { e.preventDefault(); setSel((sel + 1) % hits.length); return }
      if (e.key === 'ArrowUp') { e.preventDefault(); setSel((sel - 1 + hits.length) % hits.length); return }
      if (e.key === 'Enter' || e.key === 'Tab') { e.preventDefault(); pick(hits[sel]); return }
      if (e.key === 'Escape') { e.preventDefault(); setQ(null); return }
    }
    rest.onKeyDown?.(e)
  }

  return <div style={{ position: 'relative' }}>
    <textarea ref={ref} {...rest} value={value} onKeyDown={onKeyDown}
      onChange={(e) => { onChange(e); track(e.target) }} onClick={(e) => track(e.target)}
      onBlur={() => setTimeout(() => setQ(null), 150)} />
    {q && hits.length > 0 && <div className="mention" role="listbox" aria-label="People">
      {hits.map((p, i) => <button key={p.id} type="button" role="option" aria-selected={i === sel} className={i === sel ? 'on' : ''}
        onMouseDown={(e) => { e.preventDefault(); pick(p) }}>
        <b>{p.name || p.email}</b> <span className="meta">{p.email}{p.org ? ' · ' + p.org : ''}</span></button>)}
    </div>}
  </div>
}

const EMAIL = /^[^\s@<>,;]+@[^\s@<>,;]+\.[^\s@<>,;]+$/
// Recipient field: chips + a box. Type a name, an email or "@" + letters → pick from People; or type a full
// address and press Enter / , / ; / Tab. Backspace on an empty box removes the last chip. `exclude` = already on it.
export function RecipientInput({ id, value, onChange, exclude = [], placeholder }) {
  const [text, setText] = useState(''); const [res, setRes] = useState({ text: null, hits: [] }); const [bad, setBad] = useState(null)
  const wait = useRef(false); const [sel, setSel] = useState(0); const [open, setOpen] = useState(false)
  const taken = new Set([...exclude, ...value].map((e) => e.toLowerCase()))
  const q = text.replace(/^@/, '').trim()
  useEffect(() => {
    if (!open || (!q && !text.startsWith('@'))) { setRes({ text: null, hits: [] }); return }
    let stop = false
    const t = setTimeout(() => api('/people?limit=30' + (q ? '&q=' + encodeURIComponent(q) : ''))
      .then((r) => {
        if (stop) return
        const found = (r || []).filter((p) => p.email && EMAIL.test(p.email) && !taken.has(p.email.toLowerCase())).slice(0, 8)
        setRes({ text, hits: found }); setSel(0)
        if (wait.current) { wait.current = false; if (found.length) add(found[0].email); else setBad(text) }
      }).catch(() => { if (!stop && wait.current) { wait.current = false; setBad(text) } }), 120)
    return () => { stop = true; clearTimeout(t) }
  }, [text, open])
  // Only people found for the text as it is now: an older list must never be picked from.
  const shown = (res.text === text ? res.hits : []).filter((p) => !taken.has(p.email.toLowerCase()))
  function add(email) {
    const e = email.trim().replace(/^@/, '').replace(/[,;]$/, '')
    if (!EMAIL.test(e)) { setBad(text); return }       // keep what was typed and say so
    if (!taken.has(e.toLowerCase())) onChange([...value, e])
    setText(''); setBad(null)
  }
  function onKeyDown(e) {
    if (open && shown.length) {
      if (e.key === 'ArrowDown') { e.preventDefault(); setSel((sel + 1) % shown.length); return }
      if (e.key === 'ArrowUp') { e.preventDefault(); setSel((sel - 1 + shown.length) % shown.length); return }
      if (e.key === 'Escape') { e.preventDefault(); setOpen(false); return }
    }
    if (['Enter', 'Tab', ',', ';'].includes(e.key) && text.trim()) {
      const pickHit = open && shown.length && !EMAIL.test(q)
      if (e.key !== 'Tab' || pickHit || EMAIL.test(q)) e.preventDefault()
      if (e.key === 'Tab' && !pickHit && !EMAIL.test(q)) return                                   // just leave the box
      if (open && q && !EMAIL.test(q) && res.text !== text) { wait.current = true; return }       // still searching
      add(pickHit ? shown[sel].email : q)
      return
    }
    if (e.key === 'Backspace' && !text && value.length) onChange(value.slice(0, -1))
  }
  return <div className="recips" style={{ position: 'relative' }} onClick={(e) => e.currentTarget.querySelector('input')?.focus()}>
    {value.map((e) => <span key={e} className="tag recip">{e}<button type="button" aria-label={'Remove ' + e}
      onClick={(ev) => { ev.stopPropagation(); onChange(value.filter((x) => x !== e)) }}>×</button></span>)}
    <input id={id} value={text} placeholder={value.length ? '' : placeholder} autoComplete="off"
      onChange={(e) => { wait.current = false; setBad(null); setText(e.target.value); setOpen(true) }} onKeyDown={onKeyDown} onFocus={() => setOpen(true)}
      onBlur={() => { wait.current = false; setOpen(false); if (text.trim()) add(text) }} />
    {bad !== null && bad === text && <span className="meta" role="alert">Not added: pick a person or type a full address.</span>}
    {open && shown.length > 0 && <div className="mention" role="listbox" aria-label="People">
      {shown.map((p, i) => <button key={p.id} type="button" role="option" aria-selected={i === sel} className={i === sel ? 'on' : ''}
        onMouseDown={(e) => { e.preventDefault(); add(p.email) }}>
        <b>{p.name || p.email}</b> <span className="meta">{p.email}{p.org ? ' · ' + p.org : ''}</span></button>)}
    </div>}
  </div>
}
