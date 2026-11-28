import React, { useEffect, useState } from 'react'
import { api, post, md } from '../lib.js'
import { Hint, Loading } from '../App.jsx'

export function Settings({ status, reload }) {
  const [typed, setTyped] = useState(''); const [err, setErr] = useState(null)
  if (!status) return <Loading />
  const toggle = (enabled) => post('/settings/live-writes', { enabled, confirm: typed }).then(() => { setTyped(''); setErr(null); reload() }).catch((e) => setErr(e.message))
  return <div className="stack" style={{ maxWidth: 820 }}>
    <h1 className="h1">Settings</h1>
    <Hint id="settings">The app <b>never sends email</b>. Gmail changes (labels, Trash, drafts) only happen when you approve them, and only while the switch below is on.</Hint>
    <div className="card stack">
      <p className="cap">Gmail</p>
      <div className="item"><span>Account</span><b style={{ wordBreak: 'break-all' }}>{status.email}</b></div>
      <div className="item"><span>Mode</span><span>{status.mode === 'fake' ? 'Demo (synthetic data)' : 'Your mailbox'}</span></div>
      <div className="item"><span>Access</span><span>{status.mode === 'fake' ? 'Demo mailbox' : status.gmail_can_write ? 'Read and change (labels, Trash, drafts)' : 'Read-only'}</span></div>
      <div className="item"><span>Last sync</span><span>{status.last_sync_at || 'never'}</span></div>
      <div className="item"><span>Handled label</span><span>{status.handled_label_id || 'not found — create “0. Handled” in Gmail'}</span></div>
      <div className="item"><span>Timezone</span><span>{status.timezone}</span></div>
      <div className="item"><span>Sends email</span><b>Never</b></div>
    </div>
    {status.mode === 'live' && <div className="card stack">
      <p className="cap">Allow live Gmail changes</p>
      <div className="txt">Now: <b>{status.live_writes_allowed ? 'ON' : 'OFF'}</b>. It turns off again whenever the server restarts.</div>
      {status.live_writes_allowed ? <div><button className="btn2" onClick={() => toggle(false)}>Turn off</button></div> : <>
        <label className="lbl" htmlFor="allow">Type ALLOW to turn on</label>
        <div className="row"><input id="allow" className="inp" style={{ width: 160 }} value={typed} onChange={(e) => setTyped(e.target.value)} /><button className="btn" disabled={typed !== 'ALLOW'} onClick={() => toggle(true)}>Turn on</button></div></>}
      {!status.gmail_can_write && <div className="meta">The current connection is read-only, so changes are refused anyway. Write access is a separate Google consent.</div>}
      {err && <div className="err">{err}</div>}
    </div>}
    <div className="card stack"><p className="cap">About</p><div className="item"><span>Version</span><span>{status.version}</span></div><ReleaseNotes /></div>
  </div>
}

function ReleaseNotes() {
  const [n, setN] = useState(null)
  useEffect(() => { api('/release-notes').then(setN).catch(() => setN([])) }, [])
  return n && n.map((r) => <details key={r.version}><summary style={{ cursor: 'pointer' }}>{r.version} · {r.date} · {r.title}</summary><ul>{r.notes.map((x) => <li key={x} className="txt">{x}</li>)}</ul></details>)
}

export function Activity() {
  const [d, setD] = useState(null); const [err, setErr] = useState(null)
  useEffect(() => { api('/activity').then(setD).catch(setErr) }, [])
  return <div className="stack">
    <h1 className="h1">Activity</h1>
    <Hint id="activity">Every change you approved in Gmail, with the exact messages and the result.</Hint>
    {!d ? <Loading err={err} /> : d.length === 0 ? <div className="empty">No changes yet.</div> : <div className="tblwrap"><table className="tbl"><thead><tr><th>When</th><th>Action</th><th>Conversation</th><th>Messages</th><th>Result</th></tr></thead><tbody>
      {d.map((a, n) => <tr key={n}><td className="meta" style={{ whiteSpace: 'nowrap' }}>{(a.finished_at || a.approved_at || '').replace('T', ' ').slice(0, 16)}</td><td>{a.action}</td><td>{a.subject}</td>
        <td className="meta" style={{ wordBreak: 'break-all' }}>{JSON.parse(a.target_ids || '[]').join(', ') || '—'}</td>
        <td><span className={'tag' + (a.result === 'done' ? ' ok' : ' warn')}>{a.result}</span>{a.result_detail && <div className="meta">{a.result_detail}</div>}</td></tr>)}
    </tbody></table></div>}
  </div>
}

export function Help() {
  const [h, setH] = useState(null); const [err, setErr] = useState(null)
  useEffect(() => { api('/help').then((x) => setH(x.markdown)).catch(setErr) }, [])
  return <div className="stack" style={{ maxWidth: 860 }}>
    {!h ? <Loading err={err} /> : <div className="card md" dangerouslySetInnerHTML={{ __html: md(h) }} />}
    <div><button className="btn2" onClick={() => { Object.keys(localStorage).filter((k) => k.startsWith('om-hint-')).forEach((k) => localStorage.removeItem(k)); alert('Hints are back on every screen.') }}>Show all hints again</button></div>
  </div>
}
