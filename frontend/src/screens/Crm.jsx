import React, { useEffect, useState } from 'react'
import { api, patch, fmtDate } from '../lib.js'
import { go, Hint, Loading } from '../App.jsx'

const KINDS = [['', 'All'], ['customer', 'Customers'], ['prospect', 'Prospects'], ['lead', 'Leads'], ['vendor', 'Vendors'], ['partner', 'Partners'], ['former', 'Former'], ['unknown', 'Unsorted']]
const KIND_OPTS = ['customer', 'prospect', 'lead', 'partner', 'vendor', 'former', 'newsletter', 'unknown']

export function Orgs() {
  const [kind, setKind] = useState(''); const [q, setQ] = useState(''); const [d, setD] = useState(null); const [err, setErr] = useState(null)
  useEffect(() => { const t = setTimeout(() => api(`/orgs?${kind ? 'kind=' + kind + '&' : ''}${q ? 'q=' + encodeURIComponent(q) : ''}`).then(setD).catch(setErr), 200); return () => clearTimeout(t) }, [kind, q])
  return <div className="stack">
    <h1 className="h1">Customers and organizations</h1>
    <Hint id="orgs">Built from your mail by email domain. Open one to see its people, tasks and full history. Set the <b>type</b> (customer, prospect…) so Review and Insights rank it right.</Hint>
    <input className="inp" placeholder="Find an organization" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Find an organization" />
    <div className="pills">{KINDS.map(([k, l]) => <button key={k} className={'pill' + (kind === k ? ' on' : '')} onClick={() => setKind(k)}>{l}</button>)}</div>
    {!d ? <Loading err={err} /> : <div className="tblwrap"><table className="tbl"><thead><tr><th>Organization</th><th>Type</th><th>Last contact</th><th>Open tasks</th><th>Conversations</th></tr></thead><tbody>
      {d.map((o) => <tr key={o.id}><td><button className="subj" style={{ fontSize: 14 }} onClick={() => go('/org/' + o.id)}>{o.name}</button><div className="meta">{o.domains}</div></td>
        <td>{o.kind}</td><td>{fmtDate(o.last_ms)}<div className="meta">{o.last_subject}</div></td><td>{o.open_tasks}</td><td>{o.threads}</td></tr>)}
    </tbody></table></div>}
  </div>
}

export function Org({ param }) {
  const [o, setO] = useState(null); const [err, setErr] = useState(null)
  const load = () => api('/orgs/' + param).then(setO).catch(setErr)
  useEffect(() => { load() }, [param])
  if (!o) return <Loading err={err} />
  const max = Math.max(1, ...o.years.map((y) => y.count))
  const save = (f, v) => patch('/orgs/' + o.id, { [f]: v }).then(setO)
  return <div className="stack">
    <button className="lnk" onClick={() => go('/orgs')}>← All customers</button>
    <div className="between"><div><h1 className="h1">{o.name}</h1><div className="meta">{o.threads} conversations{o.since ? ' · since ' + o.since : ''}</div></div>
      <div className="row">
        <label className="sr" htmlFor="kind">Type</label><select id="kind" className="sel" value={o.kind} onChange={(e) => save('kind', e.target.value)}>{KIND_OPTS.map((k) => <option key={k}>{k}</option>)}</select>
        <label className="sr" htmlFor="owner">Owner</label><input id="owner" className="inp" style={{ width: 140 }} placeholder="Owner" defaultValue={o.owner || ''} onBlur={(e) => e.target.value !== (o.owner || '') && save('owner', e.target.value)} />
      </div></div>
    <Hint id="org">Everything with this organization, newest first. Add notes on how to work with them. They show next to their emails.</Hint>
    <div className="cols">
      <div className="wide stack">
        <div className="card"><label className="cap" htmlFor="notes">Notes</label>
          <textarea id="notes" className="ta" rows={3} style={{ marginTop: 6 }} defaultValue={o.notes || ''} placeholder="Contract, what matters to them, how to deal with them…" onBlur={(e) => e.target.value !== (o.notes || '') && save('notes', e.target.value)} /></div>
        <div className="card"><p className="cap">History</p>
          {o.years.map((y) => <div key={y.year}><div style={{ fontWeight: 700, color: '#3D2070', padding: '10px 0 4px', borderBottom: '1px solid #D4D0E0' }}>{y.year} · {y.count}</div>
            {y.items.map((x) => <div key={x.gmail_thread_id} className="item"><button className="lnk" style={{ padding: 0, minHeight: 0, textAlign: 'left' }} onClick={() => go('/thread/' + x.gmail_thread_id)}>{x.subject}</button><span className="meta" style={{ whiteSpace: 'nowrap' }}>{fmtDate(x.latest_ms)} · {x.message_count}</span></div>)}
            {y.count > y.items.length && <div className="meta">+ {y.count - y.items.length} more (use Search with account:{o.name.split(' ')[0]})</div>}</div>)}
        </div>
      </div>
      <div className="narrow stack">
        <div className="card"><p className="cap">People</p>{o.people.map((p) => <PersonRow key={p.id} p={p} onChange={load} />)}</div>
        <div className="card"><p className="cap">Tasks</p>{o.tasks.length ? o.tasks.map((k) => <div key={k.id} className="item"><span><span className={k.priority}>{k.priority}</span> {k.title}<br /><span className="meta">{k.status}{k.owner ? ' · ' + k.owner : ''}</span></span><span className="meta">{k.due_date || ''}</span></div>) : <div className="empty">None</div>}</div>
        <div className="card"><p className="cap">Conversations per year</p>{o.years.map((y) => <div key={y.year} style={{ display: 'grid', gridTemplateColumns: '44px 1fr 36px', gap: 8, alignItems: 'center', padding: '3px 0' }}><span className="meta">{y.year}</span><span className="bar"><span style={{ width: (y.count / max * 100) + '%' }} /></span><span className="meta" style={{ textAlign: 'right' }}>{y.count}</span></div>)}</div>
      </div>
    </div>
  </div>
}

function PersonRow({ p, onChange }) {
  const vip = p.importance === 'vip'
  return <div className="item"><span><b style={{ fontWeight: 600 }}>{p.name}</b>{vip && <span className="tag warn" style={{ marginLeft: 6 }}>VIP</span>}<br /><span className="meta" style={{ wordBreak: 'break-all' }}>{p.role ? p.role + ' · ' : ''}{p.email}</span></span>
    <button className="lnk" onClick={() => patch('/people/' + p.id, { importance: vip ? 'normal' : 'vip' }).then(onChange)}>{vip ? 'Unmark VIP' : 'Mark VIP'}</button></div>
}

export function People() {
  const [q, setQ] = useState(''); const [vipOnly, setVipOnly] = useState(false); const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const [edit, setEdit] = useState(null)
  const load = () => api(`/people?${q ? 'q=' + encodeURIComponent(q) + '&' : ''}${vipOnly ? 'importance=vip' : ''}`).then(setD).catch(setErr)
  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t) }, [q, vipOnly])
  return <div className="stack">
    <h1 className="h1">People</h1>
    <Hint id="people">Everyone you exchanged mail with. Mark the important ones <b>VIP</b>: their mail is never junk and ranks first. Add a note on how to deal with them.</Hint>
    <div className="row"><input className="inp" style={{ flex: 1, minWidth: 180 }} placeholder="Find a person or company" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Find a person" />
      <button className={'pill' + (vipOnly ? ' on' : '')} onClick={() => setVipOnly(!vipOnly)}>VIP only</button></div>
    {!d ? <Loading err={err} /> : <div className="tblwrap"><table className="tbl"><thead><tr><th>Name</th><th>Organization</th><th>Last contact</th><th>Conversations</th><th>Importance</th></tr></thead><tbody>
      {d.map((p) => <React.Fragment key={p.id}><tr>
        <td><b style={{ fontWeight: 600 }}>{p.name}</b><div className="meta" style={{ wordBreak: 'break-all' }}>{p.email}</div>{p.notes && <div className="meta">Note: {p.notes}</div>}</td>
        <td>{p.org_id ? <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/org/' + p.org_id)}>{p.org}</button> : '—'}</td>
        <td>{fmtDate(p.last_ms)}</td><td>{p.threads}</td>
        <td><select className="sel" value={p.importance} aria-label={'Importance of ' + p.name} onChange={(e) => patch('/people/' + p.id, { importance: e.target.value }).then(load)}>
          <option value="vip">VIP</option><option value="normal">Normal</option><option value="low">Low</option></select>
          <button className="lnk" style={{ marginLeft: 8 }} onClick={() => setEdit(edit === p.id ? null : p.id)}>Note</button></td></tr>
        {edit === p.id && <tr><td colSpan={5}><textarea className="ta" rows={2} defaultValue={p.notes || ''} placeholder="How to deal with this person (tone, what they care about…)"
          onBlur={(e) => patch('/people/' + p.id, { notes: e.target.value }).then(() => { setEdit(null); load() })} autoFocus /></td></tr>}
      </React.Fragment>)}
    </tbody></table></div>}
  </div>
}
