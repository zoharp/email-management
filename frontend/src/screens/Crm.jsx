import React, { useEffect, useState } from 'react'
import Star from '../Star.jsx'
import { CardFields } from './Card.jsx'
import { api, patch, post, put, del, fmtDate } from '../lib.js'
import { useNav, useTitle } from '../nav.jsx'
import { go, Hint, Loading, Prio } from '../App.jsx'
import { BatchProfiles, CAT_LABEL } from './People.jsx'

const KINDS = [['', 'All'], ['customer', 'Customers'], ['prospect', 'Prospects'], ['lead', 'Leads'], ['vendor', 'Suppliers'], ['partner', 'Partners'], ['former', 'Former'], ['unknown', 'Unsorted']]
const KIND_OPTS = ['customer', 'prospect', 'lead', 'partner', 'vendor', 'former', 'internal', 'newsletter', 'unknown']

export const KIND_LABEL = { customer: 'Customer', prospect: 'Prospect', lead: 'Lead', vendor: 'Supplier', partner: 'Partner', former: 'Former customer', internal: 'Internal', newsletter: 'Newsletter', unknown: 'Unsorted' }
const BASE_OPTS = KIND_OPTS.filter((k) => k !== 'unknown')

// Company types the user added (018). Each works like a built-in type; its value in a picker is "t:<id>".
let typesCache = null; const typesSubs = new Set()
const loadTypes = () => api('/org-types').then((t) => { typesCache = t; typesSubs.forEach((f) => f(t)); return t })
export function useOrgTypes() {
  const [t, setT] = useState(typesCache || [])
  useEffect(() => { typesSubs.add(setT); if (!typesCache) loadTypes().catch(() => {}); return () => typesSubs.delete(setT) }, [])
  return t
}
export const typeValue = (o) => (o.type_id ? 't:' + o.type_id : o.kind)
export const typeLabel = (v, types = typesCache || []) => (String(v).startsWith('t:') ? (types.find((t) => 't:' + t.id === v)?.label || 'Custom type') : KIND_LABEL[v] || v)

// Scroll a box that just opened above the phone's bottom menu.
const showWhole = (el) => el?.scrollIntoView({ block: 'nearest' })
// The type picker: built-in types, the user's own types, "+ New type…" (name it, pick what it works like) and
// "Rename a type…" (the user's own types only; starts on the one this row has).
export function TypeSelect({ value, onPick, id, label, placeholder }) {
  const types = useOrgTypes(); const [adding, setAdding] = useState(false); const [name, setName] = useState(''); const [base, setBase] = useState(''); const [err, setErr] = useState('')
  const add = (e) => { e.preventDefault(); setErr(''); post('/org-types', { label: name, base_kind: base }).then((t) => loadTypes().then(() => { setAdding(false); setName(''); setBase(''); onPick('t:' + t.id) })).catch((x) => setErr(x.message)) }
  const [ren, setRen] = useState(null)   // { id, label } while renaming
  const startRename = () => { const t = types.find((x) => 't:' + x.id === value) || types[0]; setErr(''); setAdding(false); setRen({ id: t.id, label: t.label }) }
  const rename = (e) => { e.preventDefault(); setErr(''); patch('/org-types/' + ren.id, { label: ren.label }).then(loadTypes).then(() => setRen(null)).catch((x) => setErr(x.message)) }
  const pick = (v) => { if (v === '+new') { setErr(''); setRen(null); setAdding(true) } else if (v === '+rename') startRename(); else if (v) onPick(v) }
  return <span>
    <select id={id} className="sel" value={value} aria-label={label} onChange={(e) => pick(e.target.value)}>
      {placeholder && <option value="">{placeholder}</option>}
      {KIND_OPTS.map((k) => <option key={k} value={k}>{KIND_LABEL[k]}</option>)}
      {types.length > 0 && <optgroup label="Your types">{types.map((t) => <option key={t.id} value={'t:' + t.id}>{t.label}</option>)}</optgroup>}
      <option value="+new">+ New type…</option>
      {types.length > 0 && <option value="+rename">Rename a type…</option>}</select>
    {ren && <form ref={showWhole} className="card stack" style={{ marginTop: 4, width: 260, maxWidth: '100%', scrollMarginBottom: 80 }} onSubmit={rename} onKeyDown={(e) => e.key === 'Escape' && setRen(null)}>
      <select className="sel" style={{ width: '100%' }} value={ren.id} aria-label="Type to rename" onChange={(e) => { const t = types.find((x) => x.id === +e.target.value); setErr(''); setRen({ id: t.id, label: t.label }) }}>{types.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}</select>
      <input className="inp" autoFocus onFocus={(e) => e.target.select()} value={ren.label} onChange={(e) => setRen({ ...ren, label: e.target.value })} aria-label="New name" />
      {err && <div className="err">{err}</div>}
      <span className="row"><button className="btn small" disabled={!ren.label.trim()}>Rename</button><button type="button" className="lnk" onClick={() => setRen(null)}>Cancel</button></span></form>}
    {adding && <form ref={showWhole} className="card stack" style={{ marginTop: 4, width: 260, maxWidth: '100%', scrollMarginBottom: 80 }} onSubmit={add}>
      <input className="inp" autoFocus placeholder="e.g. Distributor" value={name} onChange={(e) => setName(e.target.value)} aria-label="New type name" />
      <label className="meta">Works like (for junk, VIP and priority)
        <select className="sel" style={{ width: '100%' }} value={base} onChange={(e) => setBase(e.target.value)}><option value="">Choose…</option>{BASE_OPTS.map((k) => <option key={k} value={k}>{KIND_LABEL[k]}</option>)}</select></label>
      {err && <div className="err">{err}</div>}
      <span className="row"><button className="btn small" disabled={!name.trim() || !base}>Add</button><button type="button" className="lnk" onClick={() => setAdding(false)}>Cancel</button></span></form>}
  </span>
}

function ManageTypes({ onChange }) {
  const types = useOrgTypes(); const [err, setErr] = useState('')
  const run = (p) => { setErr(''); return p.then(loadTypes).then(onChange).catch((x) => setErr(x.message)) }
  return <div className="card"><p className="cap">Your company types</p>
    <p className="meta">Add a type from any Type list (+ New type…). Each works like a built-in type, so junk, VIP and priority rules still apply.</p>
    {!types.length && <div className="empty">None yet</div>}
    {types.map((t) => <div key={t.id} className="item">
      <input key={t.label} className="inp" style={{ flex: 1 }} defaultValue={t.label} aria-label={'Name of ' + t.label} onBlur={(e) => { const el = e.target; if (!el.value.trim()) el.value = t.label; else if (el.value !== t.label) run(patch('/org-types/' + t.id, { label: el.value }).catch((x) => { el.value = t.label; throw x })) }} />
      <select className="sel" value={t.base_kind} aria-label={t.label + ' works like'} onChange={(e) => run(patch('/org-types/' + t.id, { base_kind: e.target.value }))}>{BASE_OPTS.map((k) => <option key={k} value={k}>works like {KIND_LABEL[k]}</option>)}</select>
      <span className="meta">{t.companies}</span>
      <button className="lnk danger" onClick={() => window.confirm(`Delete "${t.label}"? Its ${t.companies} compan${t.companies === 1 ? 'y keeps' : 'ies keep'} the type "${KIND_LABEL[t.base_kind]}".`) && run(del('/org-types/' + t.id))}>Delete</button></div>)}
    {err && <div className="err">{err}</div>}</div>
}

// How a type is suggested + your own instructions (plain "domain is a type" lines apply at once; Claude reads it all).
function HowItDecides({ onSaved, onAskAgain, canAsk }) {
  const [d, setD] = useState(null); const [text, setText] = useState(''); const [msg, setMsg] = useState('')
  useEffect(() => { api('/orgs-sort/instructions').then((r) => { setD(r); setText(r.text) }).catch((x) => setMsg(x.message)) }, [])
  const save = () => put('/orgs-sort/instructions', { text }).then((r) => { setD(r); setMsg(`Saved. ${r.domain_rules.length} domain line${r.domain_rules.length === 1 ? '' : 's'} apply now${canAsk ? '; Ask Claude again to use the rest' : ''}.`); onSaved() }).catch((x) => setMsg(x.message))
  return <div className="card stack">
    <p className="cap">How the type is suggested</p>
    <ol className="meta" style={{ margin: 0, paddingLeft: 18 }}>
      <li><b>Your instructions</b> below come first. A line with a domain and a type (<i>fireflies.ai is a supplier</i>) sets that suggestion right away.</li>
      <li><b>Only mail from people at that company counts</b> (and yours to them). A colleague's message in the same thread, or a meeting-notes bot, says nothing about them.</li>
      <li><b>Mostly automatic mail</b> (noreply@, notifications, bots) and no person writing → <b>Supplier</b> (a tool you use) or <b>Newsletter</b>.</li>
      <li><b>Customer / Prospect</b> needs a person there and you both writing, plus words like licenses, validation, PO, renewal (customer) or demo, quote, pilot (prospect). A company that doesn't look medical / life-science (name or words like FDA, ISO 13485, MDR) needs much more evidence.</li>
      <li><b>Claude</b> (Ask Claude) reads the domain, the people and the latest mail with these same rules and your instructions. Nothing changes until you accept.</li>
    </ol>
    <label className="cap" htmlFor="orginstr">Your instructions</label>
    <textarea id="orginstr" className="ta" rows={6} value={text} onChange={(e) => setText(e.target.value)} placeholder="e.g. Our customers are medical device companies. otter.ai is a supplier. Distributors in Asia are partners." />
    {d && d.domain_rules.length > 0 && <div className="meta">Applied now: {d.domain_rules.map((r) => `${r.domain} → ${KIND_LABEL[r.kind] || r.kind}`).join(' · ')}</div>}
    <span className="row">
      <button className="btn small" disabled={!d || text === d.text} onClick={save}>Save</button>
      {canAsk && <button className="btn2 small" onClick={onAskAgain}>Ask Claude again (all unsorted)</button>}
      {d && text !== d.default && <button className="lnk" onClick={() => setText(d.default)}>Back to the default</button>}
    </span>
    {msg && <div className="meta" role="status">{msg}</div>}
  </div>
}

const siteHost = (u) => u.replace(/^https?:\/\/(www\.)?/i, '').replace(/\/$/, '')
const safeUrl = (u) => (/^https?:\/\//i.test(u || '') ? u : null)

// Logo from the company's own website; its first letter until there is one (or when the picture cannot be shown).
export function OrgLogo({ o, size = 32 }) {
  // A picture that fails to load (server restarting) is asked for again a few times before the letter stays.
  const [bad, setBad] = useState(false); const [tries, setTries] = useState(0)
  useEffect(() => { setBad(false); setTries(0) }, [o.id, o.logo])
  useEffect(() => {
    if (!bad || tries >= 4) return
    const t = setTimeout(() => { setTries(tries + 1); setBad(false) }, 2000 * 2 ** tries)
    return () => clearTimeout(t)
  }, [bad, tries])
  const st = { width: size, height: size }
  return o.logo && !bad
    ? <img className="orglogo" style={st} src={`/api/orgs/${o.id}/logo?v=${encodeURIComponent(o.logo)}`} alt="" loading="lazy" onError={() => setBad(true)} />
    : <span className="orglogo none" style={{ ...st, fontSize: size * 0.45 }} aria-hidden="true">{(o.display_name || o.name || '?')[0].toUpperCase()}</span>
}

function OrgSite({ o, onChange }) {
  const [busy, setBusy] = useState(false); const [err, setErr] = useState('')
  const run = (p) => { setErr(''); setBusy(true); return p.then(onChange).catch((x) => setErr(x.message)).finally(() => setBusy(false)) }
  const save = (f, v, old) => v !== old && (f !== 'name' || v.trim()) && run(patch('/orgs/' + o.id, { [f]: v.trim() }))
  return <div className="card stack"><p className="cap">Company</p>
    <div><label className="meta" htmlFor="orgname">Name</label>
      <input id="orgname" key={'n' + o.display_name} className="inp" style={{ width: '100%' }} defaultValue={o.display_name} onBlur={(e) => save('name', e.target.value, o.display_name)} /></div>
    <div><label className="meta" htmlFor="orgsite">Website</label>
      <input id="orgsite" key={'w' + o.website} className="inp" style={{ width: '100%' }} placeholder="https://…" defaultValue={o.website || ''} onBlur={(e) => save('website', e.target.value, o.website || '')} /></div>
    <div className="row"><button className="btn2 small" disabled={busy} onClick={() => run(post(`/orgs/${o.id}/site`, {}))}>{busy ? 'Working…' : 'Get name and logo from the website'}</button></div>
    {(err || o.site_error) && <div className="meta" role="status">{err || o.site_error}</div>}</div>
}

export function Orgs() {
  const [kind, setKind] = useNav('kind', ''); const [q, setQ] = useNav('q', ''); const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const [sel, setSel] = useState(new Set()); const [st, setSt] = useState(null); const [msg, setMsg] = useState('')
  const load = () => { api(`/orgs?${kind ? 'kind=' + kind + '&' : ''}${q ? 'q=' + encodeURIComponent(q) : ''}`).then(setD).catch(setErr); api('/orgs-sort').then(setSt).catch(() => {}) }
  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t) }, [kind, q])
  useEffect(() => { setSel(new Set()) }, [kind, q])
  const types = useOrgTypes(); const [manage, setManage] = useState(false)
  const mark = (ids, k) => post('/orgs-sort/bulk', { ids, kind: k }).then((r) => { setMsg(`${r.updated} marked as ${typeLabel(k)}`); setSel(new Set()); load() }).catch((x) => setMsg(x.message))
  const accept = (rows) => Promise.all(Object.entries(rows.reduce((a, o) => ((a[o.suggestion.kind] ||= []).push(o.id), a), {})).map(([k, ids]) => post('/orgs-sort/bulk', { ids, kind: k })))
    .then(() => { setMsg(`Accepted ${rows.length} suggestion${rows.length === 1 ? '' : 's'}`); setSel(new Set()); load() }).catch((x) => setMsg(x.message))
  const dismiss = (o) => post(`/orgs/${o.id}/suggestion/dismiss`, { kind: o.suggestion.kind }).then(load)
  // Claude runs on the server in the background: it keeps going when you leave this page. Here we only watch it.
  const ai = st?.ai?.running ? st.ai : null
  const wasRunning = React.useRef(false)
  useEffect(() => {
    if (!ai) {
      if (wasRunning.current) { wasRunning.current = false; if (st?.ai?.error) setMsg('Claude stopped: ' + st.ai.error); else { setMsg(`Claude suggested a type for ${st?.ai?.done || 0} companies`); setKind('suggested') }; load() }
      return
    }
    wasRunning.current = true
    const t = setTimeout(() => api('/orgs-sort').then(setSt).catch(() => {}), 3000)
    return () => clearTimeout(t)
  }, [st])
  // Names, websites and logos: the server reads the companies' own sites in the background; the list fills in as it goes.
  const [info, setInfo] = useState(null); const loadRef = React.useRef(load); loadRef.current = load
  useEffect(() => { post('/orgs-info', {}).then(setInfo).catch(() => {}) }, [])
  useEffect(() => {
    if (!info?.running) return
    const t = setTimeout(() => api('/orgs-info').then((s) => { if (s.done !== info.done || !s.running) loadRef.current(); setInfo(s) }).catch(() => {}), 4000)
    return () => clearTimeout(t)
  }, [info])
  const [how, setHow] = useState(false)
  const askClaude = (again) => { setMsg(''); post('/orgs-sort/ai', again === true ? { again: true } : {}).then((a) => setSt((s) => ({ ...s, ai: a }))).catch((x) => setMsg(x.message)) }
  const acceptAll = () => window.confirm(`Accept all ${st.suggested} suggested types?`) &&
    post('/orgs-sort/accept-all', {}).then((r) => { setMsg(`Accepted ${r.updated} suggestion${r.updated === 1 ? '' : 's'}`); setSel(new Set()); load() }).catch((x) => setMsg(x.message))
  const rows = d || []
  const all = rows.length > 0 && rows.every((o) => sel.has(o.id)); const some = !all && rows.some((o) => sel.has(o.id))
  const toggle = (id) => { const n = new Set(sel); n.has(id) ? n.delete(id) : n.add(id); setSel(n) }
  const picked = rows.filter((o) => sel.has(o.id)); const pickedSug = picked.filter((o) => o.suggestion)
  return <div className="stack">
    <h1 className="h1">Customers and organizations</h1>
    <Hint id="orgs">Built from your mail by email domain. The app suggests a type from what the mail says (licenses, validation, POs → customer; demo, quote → prospect). Accept, change or dismiss it, or tick several and mark them at once.</Hint>
    {st && (st.suggested > 0 || ai || (st.ai_ready && st.ai_todo > 0)) && <div className="card row" style={{ justifyContent: 'space-between' }}>
      <span>{st.suggested > 0 ? <><b>{st.suggested}</b> unsorted compan{st.suggested === 1 ? 'y has' : 'ies have'} a suggested type.</> : 'No suggestions yet.'}
        {ai ? <span className="meta"> Claude is reading in the background. You can leave this page; it keeps going.</span>
          : st.ai_ready && st.ai_todo > 0 && <span className="meta"> Claude can read the other {st.ai_todo} and suggest a type for each (suggestions only).</span>}</span>
      <span className="row">
        {st.suggested > 0 && kind !== 'suggested' && <button className="btn2 small" onClick={() => setKind('suggested')}>Show them</button>}
        {st.suggested > 0 && <button className="btn2 small" onClick={acceptAll}>Accept all {st.suggested}</button>}
        {st.ai_ready && (ai || st.ai_todo > 0) && <button className="btn small" disabled={!!ai} onClick={askClaude}>{ai ? `Claude is reading… ${ai.done}${ai.total != null ? ' / ' + ai.total : ''}` : 'Ask Claude'}</button>}
      </span></div>}
    <input className="inp" placeholder="Find an organization" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Find an organization" />
    <div className="pills wrap">{KINDS.map(([k, l]) => <button key={k} className={'pill' + (kind === k ? ' on' : '')} onClick={() => setKind(k)}>{l}</button>)}
      {types.map((t) => <button key={t.id} className={'pill' + (kind === 't:' + t.id ? ' on' : '')} onClick={() => setKind('t:' + t.id)}>{t.label}</button>)}
      <button className={'pill' + (kind === 'suggested' ? ' on' : '')} onClick={() => setKind('suggested')}>To check{st ? ` (${st.suggested})` : ''}</button>
      <button className={'pill' + (manage ? ' on' : '')} onClick={() => setManage(!manage)}>Types…</button>
      <button className={'pill' + (how ? ' on' : '')} onClick={() => setHow(!how)}>How it decides…</button></div>
    {manage && <ManageTypes onChange={load} />}
    {how && <HowItDecides onSaved={load} canAsk={!!st?.ai_ready && !ai} onAskAgain={() => window.confirm('Claude reads every unsorted company again with your instructions. Your “no” answers stay. Go?') && askClaude(true)} />}
    {info?.running && <div className="meta" role="status">Getting company names and logos… {info.done} / {info.total}</div>}
    {msg && <div className="meta" role="status">{msg}</div>}
    {sel.size > 0 && <div className="card row" style={{ position: 'sticky', top: 8, zIndex: 2 }}>
      <b>{sel.size} selected</b>
      <label className="sr" htmlFor="bulkkind">Mark as</label>
      <TypeSelect id="bulkkind" value="" placeholder="Mark as…" onPick={(k) => mark([...sel], k)} />
      {pickedSug.length > 0 && <button className="btn2 small" onClick={() => accept(pickedSug)}>Accept {pickedSug.length} suggestion{pickedSug.length === 1 ? '' : 's'}</button>}
      <button className="lnk" onClick={() => setSel(new Set())}>Clear</button></div>}
    {!d ? <Loading err={err} /> : <div className="tblwrap"><table className="tbl"><thead><tr>
      <th style={{ width: 32 }}><input type="checkbox" checked={all} ref={(el) => { if (el) el.indeterminate = some }} onChange={() => setSel(all ? new Set() : new Set(rows.map((o) => o.id)))} aria-label="Select all" style={{ width: 18, height: 18 }} /></th>
      <th>Organization</th><th>Type</th><th>Last contact</th><th>Open tasks</th><th>Conversations</th></tr></thead><tbody>
      {rows.map((o) => <tr key={o.id}>
        <td><input type="checkbox" checked={sel.has(o.id)} onChange={() => toggle(o.id)} aria-label={'Select ' + (o.display_name || o.name)} style={{ width: 18, height: 18 }} /></td>
        <td><div className="orgcell"><OrgLogo o={o} /><div><button className="subj" style={{ fontSize: 14 }} onClick={() => go('/org/' + o.id)}>{o.display_name || o.name}</button>
          {o.domains !== (o.display_name || o.name) && <div className="meta">{(o.domains || '').split(',').join(', ')}</div>}
          {safeUrl(o.website) && <a className="meta" href={o.website} target="_blank" rel="noopener noreferrer">{siteHost(o.website)} ↗</a>}</div></div></td>
        <td style={{ minWidth: 190 }}>
          <TypeSelect value={typeValue(o)} label={'Type of ' + o.name} onPick={(k) => mark([o.id], k)} />
          {o.suggestion && <div style={{ marginTop: 4 }}>
            <span className="tag">{o.suggestion.source === 'ai' ? 'Claude' : o.suggestion.source === 'you' ? 'Your rule' : 'Suggested'}: {KIND_LABEL[o.suggestion.kind] || o.suggestion.kind}</span>
            <button className="lnk" style={{ minHeight: 0, padding: '0 6px' }} onClick={() => mark([o.id], o.suggestion.kind)}>Accept</button>
            <button className="lnk" style={{ minHeight: 0, padding: 0 }} aria-label={'Dismiss suggestion for ' + o.name} title="Not this type" onClick={() => dismiss(o)}>✕</button>
            <div className="meta">{o.suggestion.reason}</div></div>}
        </td>
        <td>{fmtDate(o.last_ms)}<div className="meta">{o.last_subject}</div></td><td>{o.open_tasks}</td><td>{o.threads}</td></tr>)}
    </tbody></table>{!rows.length && <div className="empty" style={{ padding: 10 }}>{kind === 'suggested' ? 'Nothing left to check' : kind ? 'None of this type yet. Open "To check" to sort your companies.' : 'No organizations'}</div>}</div>}
  </div>
}

export function Org({ param }) {
  const [o, setO] = useState(null); const [err, setErr] = useState(null)
  const load = () => api('/orgs/' + param).then(setO).catch(setErr)
  useEffect(() => { load() }, [param])
  useTitle(o && (o.display_name || o.name))
  if (!o) return <Loading err={err} />
  const max = Math.max(1, ...o.years.map((y) => y.count))
  const save = (f, v) => patch('/orgs/' + o.id, { [f]: v }).then(setO)
  return <div className="stack">
    <div className="between"><div className="orgcell"><OrgLogo o={o} size={48} /><div><h1 className="h1">{o.display_name || o.name}</h1><div className="meta">{(o.domains || []).join(', ')}{safeUrl(o.website) && <> · <a href={o.website} target="_blank" rel="noopener noreferrer">{siteHost(o.website)} ↗</a></>}</div><div className="meta">{o.threads} conversations{o.since ? ' · since ' + o.since : ''}</div></div></div>
      <div className="row">
        <label className="sr" htmlFor="kind">Type</label><TypeSelect id="kind" value={typeValue(o)} label="Type" onPick={(k) => save('kind', k)} />
        <label className="sr" htmlFor="since">Customer since</label><input id="since" className="inp" style={{ width: 120 }} placeholder="Since (year)" defaultValue={o.since || ''} onBlur={(e) => e.target.value !== (o.since || '') && save('since', e.target.value)} />
        <label className="sr" htmlFor="owner">Owner</label><input id="owner" className="inp" style={{ width: 140 }} placeholder="Owner" defaultValue={o.owner || ''} onBlur={(e) => e.target.value !== (o.owner || '') && save('owner', e.target.value)} />
      </div></div>
    <Hint id="org">Everything with this organization, newest first. Its <b>Card</b> (About, How to work with them) is used when the AI writes to anyone there.</Hint>
    <div className="cols">
      <div className="wide stack">
        <div className="card stack"><p className="cap">Card</p>
          <CardFields id={'o' + o.id} item={o} company onSave={(b) => patch('/orgs/' + o.id, b).then(setO)} /></div>
        <div className="card"><p className="cap">History</p>
          {o.years.map((y) => <div key={y.year}><div style={{ fontWeight: 700, color: '#3D2070', padding: '10px 0 4px', borderBottom: '1px solid #D4D0E0' }}>{y.year} · {y.count}</div>
            {y.items.map((x) => <div key={x.gmail_thread_id} className="item"><button className="lnk" style={{ padding: 0, minHeight: 0, textAlign: 'left' }} onClick={() => go('/thread/' + x.gmail_thread_id)}><Star id={x.gmail_thread_id} />{x.subject}</button><span className="meta" style={{ whiteSpace: 'nowrap' }}>{fmtDate(x.latest_ms)} · {x.message_count}</span></div>)}
            {y.count > y.items.length && <div className="meta">+ {y.count - y.items.length} more (use Search with account:{o.name.split(' ')[0]})</div>}</div>)}
        </div>
      </div>
      <div className="narrow stack">
        <div className="card"><p className="cap">People</p>{o.people.map((p) => <PersonRow key={p.id} p={p} onChange={load} />)}</div>
        <OrgSite key={o.id} o={o} onChange={setO} />
        <Domains o={o} save={(body) => patch('/orgs/' + o.id, body).then(setO)} />
        <div className="card"><p className="cap">Tasks</p>{o.tasks.length ? o.tasks.map((k) => <div key={k.id} className="item"><span><Prio p={k.priority} /> {k.title}<br /><span className="meta">{k.status}{k.owner ? ' · ' + k.owner : ''}</span></span><span className="meta">{k.due_date || ''}</span></div>) : <div className="empty">None</div>}</div>
        <div className="card"><p className="cap">Conversations per year</p>{o.years.map((y) => <div key={y.year} style={{ display: 'grid', gridTemplateColumns: '44px 1fr 36px', gap: 8, alignItems: 'center', padding: '3px 0' }}><span className="meta">{y.year}</span><span className="bar"><span style={{ width: (y.count / max * 100) + '%' }} /></span><span className="meta" style={{ textAlign: 'right' }}>{y.count}</span></div>)}</div>
      </div>
    </div>
  </div>
}

function Domains({ o, save }) {
  const [d, setD] = useState(''); const [err, setErr] = useState('')
  const run = (body) => { setErr(''); return save(body).catch((x) => setErr(x.message)) }
  return <div className="card"><p className="cap">Email domains</p>
    <p className="meta">Mail from these domains belongs to {o.name}.</p>
    {(o.domains || []).map((x) => <div key={x} className="item"><span>{x}</span><button className="lnk danger" onClick={() => run({ remove_domains: [x] })}>Remove</button></div>)}
    <form className="row" style={{ marginTop: 6 }} onSubmit={(e) => { e.preventDefault(); d.trim() && run({ add_domains: [d.trim()] }).then(() => setD('')) }}>
      <input className="inp" style={{ flex: 1 }} placeholder="e.g. example.com" value={d} onChange={(e) => setD(e.target.value)} aria-label="Add domain" /><button className="btn2 small">Add</button></form>
    {err && <div className="err" style={{ marginTop: 6 }}>{err}</div>}</div>
}

function PersonRow({ p, onChange }) {
  const vip = p.importance === 'vip'
  return <div className="item"><span><button className="lnk" style={{ padding: 0, minHeight: 0, fontWeight: 600 }} onClick={() => go('/person/' + p.id)}>{p.name}</button>{vip && <span className="tag warn" style={{ marginLeft: 6 }}>VIP</span>}<br /><span className="meta" style={{ wordBreak: 'break-all' }}>{p.role ? p.role + ' · ' : ''}{p.category ? (CAT_LABEL[p.category] || p.category) + ' · ' : ''}{p.email}</span></span>
    <button className="lnk" style={{ whiteSpace: 'nowrap', flexShrink: 0 }} onClick={() => patch('/people/' + p.id, { importance: vip ? 'normal' : 'vip' }).then(onChange)}>{vip ? 'Unmark VIP' : 'Mark VIP'}</button></div>
}

export function People({ q: qs }) {
  const [q, setQ] = useNav('q', ''); const [vipOnly, setVipOnly] = useNav('vip', qs?.get('vip') === '1'); const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const [cat, setCat] = useNav('cat', qs?.get('category') || ''); const [scope, setScope] = useNav('scope', ''); const [batch, setBatch] = useState(qs?.get('profiles') === '1')
  const load = () => api(`/people?${q ? 'q=' + encodeURIComponent(q) + '&' : ''}${vipOnly ? 'importance=vip&' : ''}${cat ? 'category=' + cat + '&' : ''}${scope ? 'scope=' + scope : ''}`).then(setD).catch(setErr)
  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t) }, [q, vipOnly, cat, scope])
  return <div className="stack">
    <div className="between"><h1 className="h1">People</h1><div className="row"><button className="btn2 small" onClick={() => setBatch(!batch)}>Profiles</button><button className="btn2 small" onClick={() => go('/peoplestats')}>Dashboard</button></div></div>
    {batch && <BatchProfiles onClose={() => setBatch(false)} />}
    <Hint id="people">Everyone you exchanged mail with. Open a person to change anything: company, type (customer, contractor, supplier…), VIP, emails, or merge duplicates. VIP mail is never junk and ranks first.</Hint>
    <div className="row"><input className="inp" style={{ flex: 1, minWidth: 180 }} placeholder="Find a person, company, role or email" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Find a person" />
      <select className="sel" value={cat} onChange={(e) => setCat(e.target.value)} aria-label="Type"><option value="">All types</option>{Object.entries(CAT_LABEL).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
      <select className="sel" value={scope} onChange={(e) => setScope(e.target.value)} aria-label="Internal or external"><option value="">Internal + external</option><option value="external">External</option><option value="internal">Internal</option></select>
      <button className={'pill' + (vipOnly ? ' on' : '')} onClick={() => setVipOnly(!vipOnly)}>VIP only</button></div>
    {!d ? <Loading err={err} /> : <div className="tblwrap"><table className="tbl"><thead><tr><th>Name</th><th>Company</th><th>Type</th><th>Last contact</th><th>Conversations</th><th>Importance</th></tr></thead><tbody>
      {d.map((p) => <tr key={p.id}>
        <td><button className="subj" style={{ fontSize: 14 }} onClick={() => go('/person/' + p.id)}>{p.name}</button>{p.linkedin_url && <a className="litag" href={p.linkedin_url} target="_blank" rel="noreferrer" title="LinkedIn profile" aria-label={'LinkedIn of ' + p.name}>in</a>}<div className="meta" style={{ wordBreak: 'break-all' }}>{p.email}{p.role ? ' · ' + p.role : ''}</div>{p.instructions && <div className="meta">How to work with them: {p.instructions}</div>}</td>
        <td>{p.org_id ? <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/org/' + p.org_id)}>{p.org}</button> : '—'}</td>
        <td>{CAT_LABEL[p.category] || p.category}<div className="meta">{p.internal ? 'Internal' : 'External'}{p.relationship ? ' · ' + p.relationship : ''}</div></td>
        <td>{fmtDate(p.last_ms)}</td><td>{p.threads}</td>
        <td><select className="sel" value={p.importance} aria-label={'Importance of ' + p.name} onChange={(e) => patch('/people/' + p.id, { importance: e.target.value }).then(load)}>
          <option value="vip">VIP</option><option value="normal">Normal</option><option value="low">Low</option></select></td></tr>)}
    </tbody></table>{!d.length && <div className="empty" style={{ padding: 10 }}>No one matches</div>}</div>}
  </div>
}
