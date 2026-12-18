import React, { useEffect, useState } from 'react'
import { api, post, patch, put, del, md } from '../lib.js'
import { useNav } from '../nav.jsx'
import { go, Hint, Loading } from '../App.jsx'
import { Taught } from './Teach.jsx'
import { ReplyStyle } from './ReplyStyle.jsx'
import { WorkTypes } from './WorkTypes.jsx'
import { VipRules } from './VipRules.jsx'
import { WritingGuide } from './WritingGuide.jsx'
import { TextMarks } from './TextMarks.jsx'

const TREAT = [['junk', 'Junk — leave it out'], ['keep', 'Keep — never junk'], ['important', 'Important — rank first'], ['handled', 'Move to Handled'], ['trash', 'Trash']]

export default function Playbook({ q }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null); const [tab, setTab] = useNav('tab', q?.get('tab') || 'rules')
  const load = () => api('/playbook').then(setD).catch(setErr)
  useEffect(() => { load() }, [])
  if (!d) return <Loading err={err} />
  const tabs = [['rules', 'Sender rules'], ['vip', 'VIP rules'], ['types', 'Kinds of work'], ['taught', 'Taught the AI'], ['style', 'How I reply'], ['guide', 'Writing guide'], ...d.pages.filter((p) => p.key !== 'guide').map((p) => [p.key, p.title]), ['marks', 'Text marks'], ['io', 'Export / import']]
  return <div className="stack">
    <h1 className="h1">Playbook <Hint id="playbook">Teach the app how you work. <b>Your rules win</b> over its guesses. Rules never change Gmail by themselves: actions still need your approval.</Hint></h1>
    <div className="pills">{tabs.map(([k, l]) => <button key={k} className={'pill' + (tab === k ? ' on' : '')} onClick={() => setTab(k)}>{l}</button>)}</div>
    {tab === 'rules' && <Rules rules={d.rules} onChange={load} />}
    {tab === 'vip' && <VipRules />}
    {d.pages.filter((p) => p.key === tab && p.key !== 'guide').map((p) => <Page key={p.key} page={p} onSave={setD} />)}
    {tab === 'types' && <WorkTypes />}
    {tab === 'taught' && <Taught />}
    {tab === 'style' && <ReplyStyle />}
    {tab === 'guide' && <WritingGuide />}
    {tab === 'marks' && <TextMarks />}
    {tab === 'io' && <ImportExport onChange={load} />}
  </div>
}

function Rules({ rules, onChange }) {
  const [mt, setMt] = useState('domain'); const [pat, setPat] = useState(''); const [from, setFrom] = useState(''); const [tr, setTr] = useState('junk'); const [note, setNote] = useState(''); const [err, setErr] = useState(null)
  return <div className="stack">
    <form className="card stack" onSubmit={(e) => { e.preventDefault(); post('/playbook/rules', { match_type: mt, pattern: pat, treatment: tr, note, sender: mt === 'text' ? from : '' }).then(() => { setPat(''); setNote(''); setFrom(''); setErr(null); onChange() }).catch((x) => setErr(x.message)) }}>
      <p className="cap">New rule <Hint id="pb-text-rule"><span className="hp"><b>Text contains</b> looks for words in the subject or the email text.</span><span className="hp">Add <b>Only from</b> to limit it to one sender, e.g. <i>להסרה</i> from <i>smsbymail.com</i> → Trash catches SMS adverts and leaves your real SMS alone.</span></Hint></p>
      <div className="row">
        <select className="sel" value={mt} onChange={(e) => setMt(e.target.value)} aria-label="Match on"><option value="email">Email address</option><option value="domain">Domain</option><option value="subject">Subject contains</option><option value="text">Text contains</option></select>
        <input className="inp" style={{ flex: '1 1 200px' }} placeholder={mt === 'domain' ? 'newsletter.com' : mt === 'email' ? 'name@company.com' : mt === 'text' ? 'words in the subject or the email text, e.g. להסרה' : 'words in the subject'} value={pat} onChange={(e) => setPat(e.target.value)} aria-label="Pattern" />
        <select className="sel" value={tr} onChange={(e) => setTr(e.target.value)} aria-label="Treatment">{TREAT.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
      </div>
      {mt === 'text' && <input className="inp" placeholder="Only from (optional): sender address or domain, e.g. smsbymail.com" value={from} onChange={(e) => setFrom(e.target.value)} aria-label="Only from" />}
      <input className="inp" placeholder="Why (optional)" value={note} onChange={(e) => setNote(e.target.value)} aria-label="Note" />
      {err && <div className="err">{err}</div>}
      <div><button className="btn" disabled={!pat.trim()}>Add rule</button> <span className="meta">Applies at once to all saved mail. Text + sender beats email, email beats domain, domain beats subject, subject beats text alone.</span></div>
    </form>
    <ApplyRules />
    {rules.length === 0 ? <div className="empty">No rules yet.</div> : <div className="tblwrap"><table className="tbl"><thead><tr><th>Match</th><th>Treatment</th><th>Note</th><th>On</th><th /></tr></thead><tbody>
      {rules.map((r) => <tr key={r.id}><td><span className="meta">{r.match_type === 'text' ? 'text contains' : r.match_type}{r.sender ? ' · from ' + r.sender : ''}</span><div style={{ wordBreak: 'break-all' }}>{r.pattern}</div></td>
        <td><select className="sel" value={r.treatment} onChange={(e) => patch('/playbook/rules/' + r.id, { treatment: e.target.value }).then(onChange)} aria-label="Treatment">{TREAT.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></td>
        <td className="meta">{r.note}</td>
        <td><input type="checkbox" checked={!!r.enabled} onChange={() => patch('/playbook/rules/' + r.id, { enabled: r.enabled ? 0 : 1 }).then(onChange)} aria-label="Enabled" /></td>
        <td><button className="lnk danger" onClick={() => del('/playbook/rules/' + r.id).then(onChange)}>Delete</button></td></tr>)}
    </tbody></table></div>}
  </div>
}

function ApplyRules() {
  const [s, setS] = useState(null); const [busy, setBusy] = useState(false)
  const poll = () => api('/sync').then((x) => { setS(x); if (x.running) setTimeout(poll, 1500); else setBusy(false) })
  useEffect(() => { poll() }, [])
  const r = s?.last_result?.rules
  return <div className="card stack">
    <Hint id="pb-apply">Rule changes re-check all saved mail on their own: no re-scan. Only mail that stops being junk is read again from Gmail.</Hint>
    <div className="row" style={{ alignItems: 'center' }}>
      <button className="btn2" disabled={busy || s?.running} onClick={() => { setBusy(true); post('/playbook/apply-rules', {}).then(poll).catch(() => setBusy(false)) }}>
        {s?.running ? (s.phase || 'Working…') : 'Apply rules to saved mail'}</button>
      {r && !s?.running && <span className="meta">Last pass: {r.to_junk} to junk · {r.to_kept} back to kept · {r.refetched} read again from Gmail · {r.repeat_older} older repeats</span>}
    </div>
  </div>
}

function Page({ page, onSave }) {
  const [edit, setEdit] = useState(false); const [text, setText] = useState(page.body_md)
  return <div className="card stack">
    <div className="between" style={{ alignItems: 'center' }}><span className="meta">Version {page.version} · {page.updated_at?.slice(0, 10)}</span>
      <button className="btn2" onClick={() => setEdit(!edit)}>{edit ? 'Cancel' : 'Edit'}</button></div>
    {edit ? <><textarea className="ta" rows={14} value={text} onChange={(e) => setText(e.target.value)} />
      <div><button className="btn" onClick={() => put('/playbook/pages/' + page.key, { body_md: text }).then((d) => { onSave(d); setEdit(false) })}>Save</button></div></>
      : <div className="md" dangerouslySetInnerHTML={{ __html: md(page.body_md) }} />}
  </div>
}

function ImportExport({ onChange }) {
  const [files, setFiles] = useState(null); const [text, setText] = useState(''); const [prev, setPrev] = useState(null); const [err, setErr] = useState(null)
  return <div className="stack">
    <div className="card stack"><p className="cap">Export</p><div className="meta">Your Playbook as Markdown files: pages, sender rules, VIP people. No email text.</div>
      <div><button className="btn2" onClick={() => api('/playbook/export').then(setFiles)}>Show export</button></div>
      {files && Object.entries(files).map(([name, body]) => <details key={name}><summary style={{ cursor: 'pointer' }}>{name}</summary><pre className="body">{body}</pre>
        <a className="lnk" download={name} href={'data:text/markdown;charset=utf-8,' + encodeURIComponent(body)}>Download</a></details>)}</div>
    <div className="card stack"><p className="cap">Import sender rules</p><div className="meta">Paste lines like <code>- domain: news.com -&gt; junk  # why</code>. You see a preview first.</div>
      <textarea className="ta" rows={6} value={text} onChange={(e) => { setText(e.target.value); setPrev(null) }} aria-label="Rules to import" />
      {err && <div className="err">{err}</div>}
      <div className="row"><button className="btn2" onClick={() => post('/playbook/import-rules', { md: text }).then((r) => { setPrev(r); setErr(null) }).catch((x) => setErr(x.message))}>Preview</button>
        {prev && <button className="btn" onClick={() => post('/playbook/import-rules', { md: text, apply: true }).then(() => { setPrev(null); setText(''); onChange() })}>Add {prev.rules.length} rules</button>}</div>
      {prev && prev.rules.map((r, n) => <div key={n} className="meta">{r.match_type}{r.sender ? ' from ' + r.sender : ''}: {r.pattern} → {r.treatment}</div>)}</div>
  </div>
}
