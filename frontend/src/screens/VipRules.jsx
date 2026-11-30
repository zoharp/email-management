import React, { useEffect, useState } from 'react'
import { api, post, patch, del } from '../lib.js'
import { go, Hint, Loading } from '../App.jsx'

// Playbook → Important people: VIP rules in your words + the app's own suggestions + who is VIP and why (013)
const TYPE_LABEL = { org: 'One company', domain: 'Email domain', role: 'Role words', org_kind: 'Company type', writes_often: 'I write to them often' }

function Who({ r }) {
  if (!r.count) return <span className="meta">Nobody yet</span>
  return <span className="meta">{r.count} {r.count === 1 ? 'person' : 'people'}{r.names?.length ? ': ' + r.names.join(', ') + (r.count > r.names.length ? '…' : '') : ''}</span>
}

export function VipRules() {
  const [d, setD] = useState(null); const [err, setErr] = useState(null); const [msg, setMsg] = useState('')
  const [text, setText] = useState(''); const [heard, setHeard] = useState(null)
  const [form, setForm] = useState({ match_type: 'org_kind', value: 'customer' }); const [orgs, setOrgs] = useState([])
  const load = () => api('/vip').then(setD).catch(setErr)
  useEffect(() => { load(); api('/crm/options').then((o) => setOrgs(o.orgs.filter((x) => x.kind !== 'internal'))).catch(() => {}) }, [])
  const done = (r) => {
    setD(r); setErr(null)
    const c = r.changed || {}
    setMsg(c.added || c.removed ? `${c.added ? c.added + ' now VIP' : ''}${c.added && c.removed ? ' · ' : ''}${c.removed ? c.removed + ' no longer VIP' : ''}` : 'Saved — nobody changed')
  }
  const fail = (x) => setMsg('! ' + x.message)
  const add = (r, source) => post('/vip/rules', { match_type: r.match_type, value: r.value, source }).then(done).catch(fail)
  if (!d) return <Loading err={err} />
  const valueInput = () => {
    const set = (value) => setForm({ ...form, value })
    if (form.match_type === 'org_kind') return <select className="sel" value={form.value} onChange={(e) => set(e.target.value)} aria-label="Company type">
      {d.types.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
    if (form.match_type === 'org') return <select className="sel" value={form.value} onChange={(e) => set(e.target.value)} aria-label="Company">
      <option value="">Pick a company…</option>{orgs.map((o) => <option key={o.id} value={String(o.id)}>{o.name}</option>)}</select>
    const ph = { domain: 'ge.com', role: 'CEO, VP, founder', writes_often: '10' }[form.match_type]
    return <input className="inp" value={form.value} placeholder={ph} onChange={(e) => set(e.target.value)} aria-label="Value" />
  }
  return <div className="stack">
    <div className="card stack">
      <Hint id="pb-vip-rules">Tell the app who is VIP. It marks them by itself, also new people. VIP mail is never junk, gets P1 in Review and ranks first in Insights.</Hint>
      <label className="lbl" htmlFor="vip-words">Say it in your words</label>
      <textarea id="vip-words" className="ta" rows={2} value={text} placeholder="Everyone at GE and all customers, plus any CEO"
        onChange={(e) => { setText(e.target.value); setHeard(null) }} />
      <div className="row"><button className="btn2" disabled={!text.trim()} onClick={() => post('/vip/understand', { text }).then((r) => setHeard(r.rules)).catch(fail)}>Understand</button></div>
      {heard && (heard.length === 0 ? <div className="empty">I could not turn that into a rule. Try a company name, a type (customers, partners), a domain (ge.com) or a role (CEO).</div>
        : <div><p className="cap">I understood</p>{heard.map((r) => <div key={r.match_type + r.value} className="item">
          <span><b>{r.label}</b> <span className="meta">(from “{r.heard}”)</span><br /><Who r={r} /></span>
          <button className="btn small" onClick={() => add(r, 'user').then(() => setHeard((h) => { const left = h.filter((x) => x !== r); return left.length ? left : null }))}>Add</button></div>)}</div>)}
      {msg && <div className={msg.startsWith('!') ? 'err' : 'ok'}>{msg.replace(/^! /, '')}</div>}
    </div>

    <div className="card stack">
      <p className="cap">Your VIP rules</p>
      {d.rules.length === 0 ? <div className="empty">No rules yet.</div> : <div className="tblwrap"><table className="tbl"><thead><tr><th>Rule</th><th>Makes VIP</th><th>On</th><th /></tr></thead><tbody>
        {d.rules.map((r) => <tr key={r.id}>
          <td><b>{r.label}</b>{r.source === 'app' && <span className="tag" style={{ marginLeft: 6 }}>suggested</span>}{r.note && <><br /><span className="meta">{r.note}</span></>}</td>
          <td><Who r={r} /></td>
          <td><input type="checkbox" checked={!!r.enabled} aria-label={'On: ' + r.label} onChange={() => patch('/vip/rules/' + r.id, { enabled: !r.enabled }).then(done).catch(fail)} /></td>
          <td><button className="lnk" onClick={() => del('/vip/rules/' + r.id).then(done).catch(fail)}>Delete</button></td></tr>)}
      </tbody></table></div>}
      <div className="row" style={{ flexWrap: 'wrap' }}>
        <select className="sel" value={form.match_type} aria-label="Rule kind"
          onChange={(e) => setForm({ match_type: e.target.value, value: { org_kind: 'customer', writes_often: '10' }[e.target.value] || '' })}>
          {Object.entries(TYPE_LABEL).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        {valueInput()}
        <button className="btn" disabled={!String(form.value).trim()} onClick={() => add(form, 'user')}>Add rule</button></div>
      <p className="meta">Company types come from the <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/orgs')}>Customers</button> screen: mark GE as a customer and its people become VIP.</p>
    </div>

    {d.suggestions.length > 0 && <div className="card stack">
      <p className="cap">Suggested by the app</p>
      {d.suggestions.map((s) => <div key={s.match_type + s.value} className="item">
        <span><b>{s.label}</b><br /><span className="meta">{s.why}. Adds {s.new}: {s.names.join(', ')}{s.count > s.names.length ? '…' : ''}</span></span>
        <span className="row"><button className="btn small" onClick={() => add(s, 'app')}>Add</button>
          <button className="lnk" onClick={() => post('/vip/suggestions/dismiss', { match_type: s.match_type, value: s.value }).then(done).catch(fail)}>No</button></span></div>)}
    </div>}

    <div className="card stack">
      <p className="cap">VIPs now ({d.vips.length})</p>
      {d.vips.length ? d.vips.map((p) => <div key={p.id} className="item">
        <span><button className="lnk" style={{ padding: 0, minHeight: 0, fontWeight: 600 }} onClick={() => go('/person/' + p.id)}>{p.name}</button><br />
          <span className="meta">{p.org || p.email} · {p.vip_set === 'user' ? 'marked by you' : p.vip_reason}</span></span>
        {p.vip_set === 'user' && <button className="lnk" onClick={() => patch('/people/' + p.id, { importance: 'auto' }).then(load).catch(fail)}>Let the rules decide</button>}</div>)
        : <div className="empty">No VIPs yet.</div>}
      {d.kept_out.length > 0 && <><p className="cap">You said not VIP (a rule would mark them)</p>
        {d.kept_out.map((p) => <div key={p.id} className="item"><span><b>{p.name}</b><br /><span className="meta">{p.org || p.email} · rule: {p.would}</span></span>
          <button className="lnk" onClick={() => patch('/people/' + p.id, { importance: 'auto' }).then(load).catch(fail)}>Let the rules decide</button></div>)}</>}
    </div>
  </div>
}
