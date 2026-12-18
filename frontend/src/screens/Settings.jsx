import React, { useEffect, useState } from 'react'
import Star from '../Star.jsx'
import { api, post, del } from '../lib.js'
import { Hint, Loading, go } from '../App.jsx'

export function Settings({ status, reload }) {
  const [typed, setTyped] = useState(''); const [err, setErr] = useState(null)
  if (!status) return <Loading />
  const toggle = (enabled) => post('/settings/live-writes', { enabled, confirm: typed }).then(() => { setTyped(''); setErr(null); reload() }).catch((e) => setErr(e.message))
  return <div className="stack" style={{ maxWidth: 820 }}>
    <h1 className="h1">Settings <Hint id="settings">The app sends an email only if you <b>Allow sending</b> here, and only after you approve that email. Drafts are saved only when you click Save draft. Labels and Trash need <b>Allow Gmail changes</b> once, then the switch below.</Hint></h1>
    <div className="card stack">
      <p className="cap">Gmail</p>
      <div className="item"><span>Account</span><b style={{ wordBreak: 'break-all' }}>{status.email}</b></div>
      <div className="item"><span>Mode</span><span>{status.mode === 'fake' ? 'Demo (synthetic data)' : 'Your mailbox'}</span></div>
      <div className="item"><span>Access</span><span>{status.mode === 'fake' ? 'Demo mailbox' : status.gmail_can_write ? 'Read and change (labels, Trash' + (status.gmail_can_draft ? ', drafts)' : ')') : status.gmail_can_draft ? 'Read + drafts' : 'Read-only'}</span></div>
      <div className="item"><span>Last sync</span><span>{status.last_sync_at || 'never'}</span></div>
      <div className="item"><span>Handled label</span><span>{status.handled_label_id || 'not found — create “0. Handled” in Gmail'}</span></div>
      <div className="item"><span>Timezone</span><span>{status.timezone}</span></div>
      <div className="item"><span>Sends email</span><b>{status.gmail_can_send ? 'Only emails you approve, one by one' : 'No'}</b></div>
      {status.mode === 'live' && <div><button className="btn2" onClick={() => post('/logout', {}).then(() => window.dispatchEvent(new Event('om-auth')))}>Sign out</button></div>}
    </div>
    {status.mode === 'live' && <div className="card stack">
      <p className="cap">Drafts in Gmail</p>
      <div className="txt">Now: <b>{status.gmail_can_draft ? 'Allowed' : 'Not allowed'}</b>. With drafts allowed, <b>Save draft</b> on a conversation puts an unsent reply in your Gmail Drafts. You read it and send it from Gmail yourself.</div>
      {status.gmail_can_draft
        ? <div><button className="btn2" onClick={() => del('/settings/drafts').then(reload)}>Turn off drafts</button></div>
        : <div><a className="btn" href="/api/auth/google?drafts=1">Allow drafts</a></div>}
      <div className="meta">Google calls this permission “Manage drafts and send emails”. That is the only Google permission that allows drafts. With this permission the app only creates and updates drafts. Sending has its own permission, below.</div>
    </div>}
    <div className="card stack" id="set-sending">
      <p className="cap">Send email</p>
      <div className="txt">Now: <b>{status.mode === 'fake' ? 'Demo (nothing really goes out)' : status.gmail_can_send ? 'Allowed' : 'Not allowed'}</b>. You allow it once here. After that, <b>Send…</b> on a conversation shows you the exact email and everyone who gets it. It goes out only when you click <b>Send now</b>. Every email needs your approval: Review, My assistant and the AI can’t send.</div>
      {status.mode === 'live' && (status.gmail_can_send
        ? <div><button className="btn2" onClick={() => del('/settings/sending').then(reload)}>Turn off sending</button></div>
        : <div><a className="btn" href="/api/auth/google?outgoing=1">Allow sending</a></div>)}
      <div className="meta">Google calls this permission “Send email on your behalf”. It can’t read or change your mail. A sent email can’t be taken back.</div>
    </div>
    {status.mode === 'live' && <div className="card stack">
      <p className="cap">Gmail changes (labels, Trash)</p>
      <div className="txt">Now: <b>{status.gmail_can_write ? 'Allowed' : 'Not allowed'}</b>. With changes allowed, approved Review actions can move mail to <b>0. Handled</b> or to Trash. Each batch still needs the switch below and your approval.</div>
      {status.gmail_can_write
        ? <div><button className="btn2" onClick={() => del('/settings/changes').then(reload)}>Turn off Gmail changes</button></div>
        : <div><a className="btn" href="/api/auth/google?modify=1">Allow Gmail changes</a></div>}
      <div className="meta">Google calls this permission “Read, compose, and send emails from your Gmail account”, which is broader than what the app uses. The app only changes labels and moves mail to Trash, where Gmail keeps it for 30 days. It never deletes mail, and it sends nothing with this permission.</div>
    </div>}
    {status.mode === 'live' && <div className="card stack">
      <p className="cap">Allow live Gmail changes (labels, Trash)</p>
      <div className="txt">Now: <b>{status.live_writes_allowed ? 'ON' : 'OFF'}</b>. It stays on until you turn it off.</div>
      {status.live_writes_allowed ? <div><button className="btn2" onClick={() => toggle(false)}>Turn off</button></div> : <>
        <label className="lbl" htmlFor="allow">Type ALLOW to turn on</label>
        <div className="row"><input id="allow" className="inp" style={{ width: 160 }} value={typed} onChange={(e) => setTyped(e.target.value)} /><button className="btn" disabled={typed !== 'ALLOW'} onClick={() => toggle(true)}>Turn on</button></div></>}
      {!status.gmail_can_write && <div className="meta">Labels and Trash also need <b>Allow Gmail changes</b> above, so they are refused for now. Drafts do not need this switch.</div>}
      {err && <div className="err">{err}</div>}
    </div>}
    <ModelsCard />
    <SemanticCard />
    <div className="card stack"><p className="cap">About</p><div className="item"><span>Version</span><span>{status.version} · <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/releases')}>Release notes</button></span></div></div>
  </div>
}

function ModelsCard() {
  const [s, setS] = useState(null); const [err, setErr] = useState(null)
  useEffect(() => { api('/settings/models').then(setS).catch((e) => setErr(e.message)) }, [])
  if (!s) return err ? <div className="err">{err}</div> : null
  const save = (body) => post('/settings/models', body).then((r) => { setS(r); setErr(null) }).catch((e) => setErr(e.message))
  const name = (id) => (s.choices.find((c) => c.id === id) || { name: id }).name
  return <div className="card stack" id="set-models">
    <p className="cap">Claude models <Hint id="models">Cheapest first: <b>Haiku</b> for many short jobs, <b>Sonnet</b> for reading long conversations, <b>Opus</b> only where quality matters most. Each feature says which fits.</Hint></p>
    <div className="txt">Which Claude model each feature uses. A change applies from the next Claude call. After a change, check
      the quality on a few cards and the cost on <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/usage')}>Claude usage</button>.
      To cap what you pay, set the <b>Daily limit</b> there.</div>
    <ul className="meta" style={{ margin: 0, paddingLeft: 18 }}>{s.choices.map((c) => <li key={c.id}><b>{c.name}</b>: {c.note}</li>)}</ul>
    {s.features.map((f) => <div key={f.id} style={{ borderTop: '1px solid var(--line, #eee)', paddingTop: 8 }}>
      <div className="item">
        <span><b>{f.name}</b></span>
        <select className="inp" style={{ width: 'auto' }} value={f.model} aria-label={f.name} onChange={(e) => save({ [f.id]: e.target.value })}>
          {s.choices.map((c) => <option key={c.id} value={c.id}>{c.name}{c.id === f.default ? ' (recommended)' : ''}</option>)}
        </select>
      </div>
      {f.hint && <div className="meta">{f.hint}{f.model !== f.default ? ` Recommended: ${name(f.default)}.` : ''}</div>}
    </div>)}
    <div className="row">
      <button className="btn2" onClick={() => save({ all: 'claude-opus-5-5' })}>All back to Opus</button>
      <button className="btn2" onClick={() => save(Object.fromEntries(s.features.map((f) => [f.id, 'default'])))}>Defaults</button>
    </div>
    <div className="meta"><b>Defaults</b> puts every feature back on its recommended model.</div>
    {err && <div className="err">{err}</div>}
  </div>
}

function SemanticCard() {
  const [s, setS] = useState(null); const [err, setErr] = useState(null)
  const load = () => api('/settings/semantic').then(setS).catch(setErr)
  useEffect(() => { load(); const t = setInterval(load, 5000); return () => clearInterval(t) }, [])
  if (!s || !s.available) return null
  const set = (enabled) => post('/settings/semantic', { enabled }).then(setS).catch((e) => setErr(e.message))
  return <div className="card stack">
    <p className="cap">Search by meaning</p>
    <div className="txt">Finds emails about the same thing even when the words differ. It runs on this server; no email text is sent anywhere.</div>
    <div className="item"><span>Now</span><b>{s.enabled ? 'ON' : 'OFF'}</b></div>
    <div className="item"><span>Emails learned</span><span>{s.indexed.toLocaleString()} of {s.total.toLocaleString()}{s.running ? ' (working…)' : ''}</span></div>
    {s.error && <div className="err">Learning stopped: {s.error}. Word search still works.</div>}
    <div><button className="btn2" onClick={() => set(!s.enabled)}>{s.enabled ? 'Turn off (words only)' : 'Turn on'}</button></div>
    {err && <div className="err">{String(err)}</div>}
  </div>
}

// "New" next to the version until the release notes of this version have been opened (per browser).
const SEEN = 'om-seen-version'
export const isNewVersion = (v) => !!v && localStorage.getItem(SEEN) !== v

function ReleaseNotes({ open = 0 }) {
  const [n, setN] = useState(null)
  useEffect(() => { api('/release-notes').then(setN).catch(() => setN([])) }, [])
  return n && n.map((r, i) => <details key={r.version} open={i < open}><summary style={{ cursor: 'pointer' }}><b>{r.version}</b> · {r.date} · {r.title}</summary>
    <ul>{r.notes.map((x) => <li key={x} className="txt">{x}</li>)}</ul></details>)
}

export function ReleaseNotesScreen({ status }) {
  useEffect(() => { if (status?.version) localStorage.setItem(SEEN, status.version) }, [status?.version])
  return <div className="stack">
    <h1 className="h1">Release notes <Hint id="releases">What changed in each version, newest first. You are on version {status?.version}.</Hint></h1>
    <div className="card stack"><ReleaseNotes open={1} /></div>
  </div>
}

const UNDOABLE = ['handled', 'latest', 'trash', 'trash_thread', 'reply', 'follow']

export function Activity() {
  const [d, setD] = useState(null); const [err, setErr] = useState(null); const [busy, setBusy] = useState(null); const [msg, setMsg] = useState('')
  const load = () => api('/activity').then(setD).catch(setErr)
  useEffect(() => { load() }, [])
  // Undo (D78): puts back only what this action changed; a sent email cannot be undone
  const undo = (a) => {
    setBusy(a.item); setMsg('')
    post('/actions/undo', { item_ids: [a.item] }).then((r) => { const x = r.items[0]; if (!x.ok) setMsg(x.detail) })
      .catch((e) => setMsg(e.message)).finally(() => { setBusy(null); load() })
  }
  return <div className="stack">
    <h1 className="h1">Activity <Hint id="activity">Every change you approved in Gmail, with the exact messages and the result. Undo puts one back as it was.</Hint></h1>
    {msg && <div className="err">{msg}</div>}
    {!d ? <Loading err={err} /> : d.length === 0 ? <div className="empty">No changes yet.</div> : <div className="tblwrap"><table className="tbl"><thead><tr><th>When</th><th>Action</th><th>Conversation</th><th>Messages</th><th>Result</th></tr></thead><tbody>
      {d.map((a, n) => <tr key={n}><td className="meta" style={{ whiteSpace: 'nowrap' }}>{(a.finished_at || a.approved_at || '').replace('T', ' ').slice(0, 16)}</td><td>{a.action}</td><td><Star id={a.gmail_thread_id} />{a.subject}</td>
        <td className="meta" style={{ wordBreak: 'break-all' }}>{JSON.parse(a.target_ids || '[]').join(', ') || '—'}</td>
        <td><span className={'tag' + (a.undone_at ? '' : a.result === 'done' ? ' ok' : ' warn')}>{a.undone_at ? 'undone' : a.result}</span>{a.result_detail && <div className="meta">{a.result_detail}</div>}
          {a.undo_detail && <div className="meta">{a.undo_detail}</div>}
          {a.item && a.result === 'done' && !a.undone_at && UNDOABLE.includes(a.action) &&
            <button className="lnk" style={{ padding: 0, minHeight: 0 }} disabled={busy === a.item} onClick={() => undo(a)}>{busy === a.item ? 'Undoing…' : 'Undo'}</button>}</td></tr>)}
    </tbody></table></div>}
  </div>
}

