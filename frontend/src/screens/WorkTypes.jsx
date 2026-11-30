import React, { useEffect, useState } from 'react'
import { api, put, del, ACTIONS, actionLabel } from '../lib.js'
import { Hint, Loading, Prio } from '../App.jsx'

// Playbook → Kinds of work: what you taught from Review cards ("GE maintenance → P2, Nancy, Nikunj, topic GE")
export function WorkTypes() {
  const [rows, setRows] = useState(null); const [err, setErr] = useState(null); const [edit, setEdit] = useState(null)
  const load = () => api('/work-types').then(setRows).catch(setErr)
  useEffect(() => { load() }, [])
  if (!rows) return <Loading err={err} />
  const save = async () => { setRows(await put('/work-types/' + edit.id, edit)); setEdit(null) }
  return <div className="card stack">
    <Hint id="pb-types">Kinds of work you taught from Review (<b>Kind of work</b> on a card). An email that matches gets the suggestion: priority, who does it, topic.</Hint>
    {rows.length === 0 ? <div className="empty">None yet. Open a Review card, fill <b>Kind of work</b> and tick <b>Remember</b>.</div> :
      <div className="tblwrap"><table className="tbl"><thead><tr><th>Kind of work</th><th>Matches</th><th>Suggests</th><th>Used</th><th>On</th><th /></tr></thead><tbody>
        {rows.map((w) => edit?.id === w.id ? <tr key={w.id}>
          <td><input className="inp" value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} aria-label="Name" /></td>
          <td><input className="inp" placeholder="domain" value={edit.match_domain || ''} onChange={(e) => setEdit({ ...edit, match_domain: e.target.value })} aria-label="Domain" />
            <input className="inp" placeholder="words, comma-separated" value={edit.match_words || ''} onChange={(e) => setEdit({ ...edit, match_words: e.target.value })} aria-label="Words" /></td>
          <td><select className="sel" value={edit.priority || ''} onChange={(e) => setEdit({ ...edit, priority: e.target.value || null })} aria-label="Priority">
              <option value="">—</option>{['P1', 'P2', 'P3'].map((p) => <option key={p}>{p}</option>)}</select>
            <input className="inp" placeholder="owners" value={edit.owners || ''} onChange={(e) => setEdit({ ...edit, owners: e.target.value })} aria-label="Owners" />
            <select className="sel" value={edit.action || ''} onChange={(e) => setEdit({ ...edit, action: e.target.value || null })} aria-label="Action">
              <option value="">Any action</option>{ACTIONS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></td>
          <td>{w.uses}</td><td />
          <td><button className="lnk" onClick={save}>Save</button> <button className="lnk" onClick={() => setEdit(null)}>Cancel</button></td></tr>
        : <tr key={w.id}>
          <td><b>{w.name}</b></td>
          <td className="meta">{w.match_domain || 'any sender'}{w.match_words ? ' · ' + w.match_words : ''}</td>
          <td>{w.priority && <Prio p={w.priority} />} {w.owners}{w.topic_title || w.topic_key ? ' · topic ' + (w.topic_title || w.topic_key) : ''}{w.action ? ' · ' + actionLabel(w.action) : ''}</td>
          <td>{w.uses}</td>
          <td><input type="checkbox" checked={!!w.enabled} aria-label="On" onChange={async () => setRows(await put('/work-types/' + w.id, { enabled: !w.enabled }))} /></td>
          <td><button className="lnk" onClick={() => setEdit({ ...w })}>Edit</button> <button className="lnk" onClick={async () => setRows(await del('/work-types/' + w.id))}>Delete</button></td></tr>)}
      </tbody></table></div>}
  </div>
}
