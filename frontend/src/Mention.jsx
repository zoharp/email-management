import React, { useEffect, useRef, useState } from 'react'
import { TeamTag } from './TeamTag.jsx'
import { api } from './lib.js'
import { useOrgsFor, OrgMark, recipClass } from './RecipLogo.jsx'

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
        <b>{p.name || p.email}</b><TeamTag email={p.email} /> <span className="meta">{p.email}{p.org ? ' · ' + p.org : ''}</span></button>)}
    </div>}
  </div>
}

const EMAIL = /^[^\s@<>,;]+@[^\s@<>,;]+\.[^\s@<>,;]+$/
// Email groups (025): one list for every recipient field on the screen.
let groupList = null; const groupSubs = new Set()
const setGroups = (g) => { groupList = g; groupSubs.forEach((f) => f(g)) }
function useGroups(on) {
  const [g, set] = useState(groupList || [])
  useEffect(() => {
    if (!on) return
    groupSubs.add(set)
    api('/email-groups').then(setGroups).catch(() => {})
    return () => { groupSubs.delete(set) }
  }, [on])
  return on ? g : []
}

// Recipient field: chips + a box. Type a name, an email or "@" + letters → pick from People; or type a full
// address and press Enter / , / ; / Tab. A saved group's name offers the group: picking it adds its addresses. Backspace on an empty box removes the last chip. `exclude` = already on it.
export function RecipientInput({ id, value, onChange, exclude = [], placeholder, noGroups = false, pending }) {
  const [text, setText] = useState(''); const [res, setRes] = useState({ text: null, hits: [] }); const [bad, setBad] = useState(null)
  const wait = useRef(false); const [sel, setSel] = useState(0); const [open, setOpen] = useState(false)
  const taken = new Set([...exclude, ...value].map((e) => e.toLowerCase()))
  const q = text.replace(/^@/, '').trim()
  const groups = useGroups(!noGroups); const [box, setBox] = useState(null)
  const orgOf = useOrgsFor(value)
  const ql = q.toLowerCase()
  const hitGroups = !open || (!q && !text.startsWith('@')) ? []
    : groups.filter((g) => g.name.toLowerCase().split(/\s+/).some((w) => w.startsWith(ql)) || g.name.toLowerCase().includes(ql)).slice(0, 5)
  if (pending) pending.current = text.trim()   // the owner can see text that is not an address yet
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
  const shown = [...hitGroups.map((group) => ({ group })), ...(res.text === text ? res.hits : []).filter((p) => !taken.has(p.email.toLowerCase()))]
  const fresh = (g) => g.emails.filter((e) => !taken.has(e.toLowerCase()))
  function pick(x) {
    if (!x.group) { add(x.email); return }
    onChange([...value, ...fresh(x.group)]); setText(''); setBad(null)
  }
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
      if (open && q && !shown.length && !EMAIL.test(q) && res.text !== text) { wait.current = true; return }       // still searching
      if (pickHit) pick(shown[sel] || shown[0]); else add(q)
      return
    }
    if (e.key === 'Backspace' && !text && value.length) onChange(value.slice(0, -1))
  }
  return <div style={{ minWidth: 0 }}><div className="recips" style={{ position: 'relative' }} onClick={(e) => e.currentTarget.querySelector('input')?.focus()}>
    {value.map((e) => <span key={e} className={'tag recip ' + recipClass(orgOf(e))}><OrgMark org={orgOf(e)} />{e}<button type="button" aria-label={'Remove ' + e}
      onClick={(ev) => { ev.stopPropagation(); onChange(value.filter((x) => x !== e)) }}>×</button></span>)}
    <input id={id} value={text} placeholder={value.length ? '' : placeholder} autoComplete="off"
      onChange={(e) => { wait.current = false; setBad(null); setText(e.target.value); setSel(0); setOpen(true) }} onKeyDown={onKeyDown} onFocus={() => setOpen(true)}
      onBlur={() => { wait.current = false; setOpen(false); if (text.trim()) add(text) }} />
    {bad !== null && bad === text && <span className="meta" role="alert">Not added: pick a person or type a full address.</span>}
    {open && shown.length > 0 && <div className="mention" role="listbox" aria-label={hitGroups.length ? 'Groups and people' : 'People'}>
      {shown.map((p, i) => <button key={p.group ? 'g' + p.group.id : p.id} type="button" role="option" aria-selected={i === sel} className={i === sel ? 'on' : ''}
        title={p.group?.emails.join(', ')} onMouseDown={(e) => { e.preventDefault(); pick(p) }}>
        {p.group ? <><b>{p.group.name}</b> <span className="meta">group · {fresh(p.group).length ? p.group.emails.length + (p.group.emails.length === 1 ? ' person' : ' people') : 'everyone is already added'}</span></>
          : <><b>{p.name || p.email}</b><TeamTag email={p.email} /> <span className="meta">{p.email}{p.org ? ' · ' + p.org : ''}</span></>}</button>)}
    </div>}
  </div>
    {!noGroups && (value.length > 1 || groups.length > 0) && <div className="row" style={{ gap: 12, marginTop: 2 }}>
      {value.length > 1 && <button type="button" className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => setBox(value)}>Save as group</button>}
      {groups.length > 0 && <button type="button" className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => setBox([])}>Groups</button>}</div>}
    {box && <GroupsBox start={box} groups={groups} onClose={() => setBox(null)} />}
  </div>
}

// Save, edit and delete email groups. `start` = the addresses to save as a new group ([] = just show the groups).
function GroupsBox({ start, groups, onClose }) {
  const blank = { id: null, name: '', emails: [] }
  const [form, setForm] = useState(start.length ? { ...blank, emails: start } : null)
  const [err, setErr] = useState(null); const [busy, setBusy] = useState(false); const [sure, setSure] = useState(null)
  const pending = useRef('')
  async function run(method, path, body, done) {
    setBusy(true); setErr(null)
    try { setGroups(await api('/email-groups' + path, { method, body })); done() } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  function save() {
    const last = pending.current.replace(/[,;]$/, ''); let emails = form.emails
    if (EMAIL.test(last)) emails = [...emails, last]   // typed, not a chip yet
    else if (last) { setErr(`“${pending.current}” is not added: pick a person or type a full address.`); return }
    run(form.id ? 'PUT' : 'POST', form.id ? '/' + form.id : '', { name: form.name, emails },
      () => (start.length && !form.id ? onClose() : setForm(null)))
  }
  function edit(f) { pending.current = ''; setErr(null); setSure(null); setForm(f) }
  const close = () => { if (!busy) onClose() }
  return <div className="overlay" role="dialog" aria-modal="true" aria-label="Email groups" onKeyDown={(e) => { if (e.key === 'Escape' && !e.defaultPrevented) close() }}><div className="modal">
    <h2>{form ? (form.id ? 'Edit group' : 'Save as group') : 'Email groups'}</h2>
    {form ? <>
      <label className="lbl" htmlFor="grp-name">Group name</label>
      <input id="grp-name" className="inp" autoFocus maxLength={60} value={form.name} placeholder="e.g. Fireflies team" onChange={(e) => setForm({ ...form, name: e.target.value })}
        onKeyDown={(e) => { if (e.key === 'Enter' && form.name.trim() && form.emails.length && !busy) { e.preventDefault(); save() } }} />
      <label className="lbl" htmlFor="grp-emails">Emails ({form.emails.length})</label>
      <RecipientInput key={form.id || 'new'} id="grp-emails" noGroups pending={pending} value={form.emails} placeholder="Name, email or @…"
        onChange={(emails) => setForm((f) => ({ ...f, emails }))} />
      <div className="meta">Next time, type the group's name in To or Cc and pick it: its emails are filled in.</div>
    </> : groups.length ? groups.map((g) => <div key={g.id} className="between" style={{ alignItems: 'center', gap: 8 }}>
      <div style={{ minWidth: 0, overflowWrap: 'anywhere' }}><b>{g.name}</b><div className="meta">{g.emails.join(', ')}</div></div>
      <div className="row" style={{ flexShrink: 0 }}>
        <button type="button" className="btn2" disabled={busy} aria-label={'Edit ' + g.name} onClick={() => edit(g)}>Edit</button>
        {sure === g.id ? <button type="button" className="btn2" disabled={busy} onClick={() => run('DELETE', '/' + g.id, undefined, () => setSure(null))}>Delete it?</button>
          : <button type="button" className="btn2" disabled={busy} aria-label={'Delete ' + g.name} onClick={() => setSure(g.id)}>Delete</button>}</div></div>)
      : <div className="meta">No groups yet.</div>}
    {err && <div className="err" role="alert">{err}</div>}
    {/* keep the focus: leaving the emails box adds a chip, moves these buttons and loses the click */}
    <div className="row" onMouseDown={(e) => e.preventDefault()}>
      {form ? <><button type="button" className="btn" disabled={busy || !form.name.trim() || !form.emails.length} onClick={save}>{busy ? 'Saving…' : 'Save group'}</button>
        <button type="button" className="btn2" disabled={busy} onClick={() => (start.length && !form.id ? onClose() : edit(null))}>Cancel</button></>
        : <><button type="button" className="btn2" onClick={() => edit(blank)}>New group</button><button type="button" className="btn2" onClick={close}>Close</button></>}</div>
  </div></div>
}
