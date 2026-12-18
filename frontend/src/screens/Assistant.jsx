import React, { useEffect, useState } from 'react'
import Star from '../Star.jsx'
import { api, post, patch, put, del, fmtDate } from '../lib.js'
import { go, Hint, Loading } from '../App.jsx'

// My assistant (017): standing instructions it follows after every scan; what it did, each with Undo.
const KIND = { task: 'Made a task', handle: 'Set handling', vip: 'Marked VIP', company_type: 'Set company type', review: 'Suggested in Review', topic: 'Added to topic' }
const ENGINE = [['auto', 'Automatic'], ['rules', 'Plain rules'], ['ai', 'Claude']]

function Uses({ i }) {
  if (i.blocked) return <span className="tag warn">Needs Claude: add a key or raise the cap</span>
  if (i.unread) return <span className="tag warn">Plain rules can't read it, so it does nothing: reword it or choose Automatic</span>
  return i.uses === 'rules' ? <span className="tag ok">Plain rules · free</span> : <span className="tag">Claude reads new mail</span>
}

export default function Assistant() {
  const [d, setD] = useState(null); const [err, setErr] = useState(null); const [msg, setMsg] = useState('')
  const [text, setText] = useState(''); const [plan, setPlan] = useState(null); const [busy, setBusy] = useState(false)
  const [edit, setEdit] = useState(null); const [cap, setCap] = useState('')
  const load = () => api('/assistant').then((x) => { setD(x); setCap(String(x.cap)) }).catch(setErr)
  useEffect(() => { load() }, [])
  useEffect(() => {                          // show how it reads the sentence while you type
    if (text.trim().length < 6) { setPlan(null); return }
    const t = setTimeout(() => post('/assistant/understand', { text }).then(setPlan).catch(() => {}), 350)
    return () => clearTimeout(t)
  }, [text])
  const did = (r) => {
    setD(r); setErr(null)
    const n = r.run?.actions
    setMsg(r.run ? (n ? `Done: ${n} new ${n === 1 ? 'action' : 'actions'} below.` : 'Followed it: nothing to do in recent mail yet.') + (r.run.note ? ' ' + r.run.note : '') : '')
  }
  const fail = (x) => setMsg('! ' + x.message)
  const work = (p) => { setBusy(true); setMsg(''); return p.then(did).catch(fail).finally(() => setBusy(false)) }
  const addText = (t) => work(post('/assistant/instructions', { text: t })).then(() => setText(''))
  if (!d) return <Loading err={err} />
  const pending = d.actions.filter((a) => a.status === 'proposed' && !a.outdated).length
  return <div className="stack">
    <div className="between"><h1 className="h1">My assistant <Hint id="assistant">Write what you want done. After every scan the assistant does it: tasks, priority, owner, VIP, company type. Gmail steps wait in Review for your OK. Undo anything below.</Hint></h1>
      <label className="row" style={{ gap: 6 }}><input type="checkbox" checked={d.on} aria-label="Assistant on"
        onChange={() => put('/assistant/settings', { on: !d.on }).then(setD).catch(fail)} /> {d.on ? 'On' : 'Off'}</label></div>

    <div className="card stack">
      <label className="lbl" htmlFor="as-new">New instruction</label>
      <textarea id="as-new" className="ta" rows={2} value={text} onChange={(e) => setText(e.target.value)}
        placeholder="A customer asked me something and nobody answered in 2 days: make me a P1 task" />
      {plan && <div className="meta">{plan.clear ? <>I read it as: <b>{plan.said}</b> (plain rules, free)</>
        : <>Not clear to the plain rules{plan.said.includes('nothing to do') ? '' : <> (I see: {plan.said})</>}. <b>Claude will read new mail for it</b>, within your daily cap.</>}</div>}
      <div className="row"><button className="btn" disabled={busy || text.trim().length < 4} onClick={() => addText(text)}>{busy ? 'Working…' : 'Add and do it now'}</button></div>
      {msg && <div className={msg.startsWith('!') ? 'err' : 'ok'}>{msg.replace(/^! /, '')}</div>}
    </div>

    <div className="card stack">
      <p className="cap">Instructions ({d.instructions.length})</p>
      {d.instructions.length === 0 ? <div className="empty">None yet. Write one above, or add an idea below.</div>
        : d.instructions.map((i) => <div key={i.id} className="item">
          {edit?.id === i.id ? <span className="stack" style={{ flex: 1 }}>
            <textarea className="ta" rows={2} value={edit.text} onChange={(e) => setEdit({ ...edit, text: e.target.value })} aria-label="Instruction" />
            <span className="row"><select className="sel" value={edit.engine} onChange={(e) => setEdit({ ...edit, engine: e.target.value })} aria-label="How">
              {ENGINE.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
              <button className="btn small" disabled={busy} onClick={() => work(patch('/assistant/instructions/' + i.id, { text: edit.text, engine: edit.engine })).then(() => setEdit(null))}>Save</button>
              <button className="lnk" onClick={() => setEdit(null)}>Cancel</button></span></span>
            : <span style={{ flex: 1 }}><b>{i.text}</b><br /><span className="meta">{i.uses === 'rules' ? i.said : 'Claude decides for each new conversation'} · {i.actions} done</span> <Uses i={i} /></span>}
          {edit?.id !== i.id && <span className="row" style={{ alignItems: 'center' }}>
            <input type="checkbox" checked={!!i.enabled} aria-label={'On: ' + i.text} onChange={() => work(patch('/assistant/instructions/' + i.id, { enabled: !i.enabled }))} />
            <button className="lnk" onClick={() => setEdit({ id: i.id, text: i.text, engine: i.engine })}>Change</button>
            <button className="lnk" onClick={() => del('/assistant/instructions/' + i.id).then(setD).catch(fail)}>Delete</button></span>}
        </div>)}
      <div className="row" style={{ flexWrap: 'wrap', alignItems: 'center' }}>
        <button className="btn2" disabled={busy} onClick={() => work(post('/assistant/run', {}))}>Run now</button>
        <span className="meta">{d.last_run ? `Last run ${fmtDate(Date.parse(d.last_run.started_at), true)}: ${d.last_run.threads} conversations, ${d.last_run.actions} actions${d.last_run.note ? ' · ' + d.last_run.note : ''}` : 'Runs after every scan.'}</span></div>
      <div className="row" style={{ flexWrap: 'wrap', alignItems: 'center' }}>
        <label className="lbl" htmlFor="as-cap" style={{ margin: 0 }}>Claude daily cap $</label>
        <input id="as-cap" className="inp" style={{ width: 80 }} value={cap} onChange={(e) => setCap(e.target.value)}
          onBlur={() => cap !== String(d.cap) && put('/assistant/settings', { cap: Number(cap) }).then(setD).catch(fail)} />
        <span className="meta">Spent today: ${d.spent_today.toFixed(2)}{!d.ai_key && ' · no Claude key: plain rules only'}. <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/usage')}>Claude usage</button></span></div>
    </div>

    {d.ideas.length > 0 && <div className="card stack">
      <p className="cap">Ideas</p>
      {d.ideas.slice(0, 6).map((x) => <div key={x.text} className="item"><span><b>{x.text}</b><br /><span className="meta">{x.why}</span></span>
        <span className="row"><button className="btn small" disabled={busy} onClick={() => addText(x.text)}>Add</button>
          <button className="lnk" onClick={() => post('/assistant/ideas/dismiss', { text: x.text }).then(setD).catch(fail)}>No</button></span></div>)}
    </div>}

    <div className="card stack">
      <p className="cap">What the assistant did</p>
      {pending > 0 && <div className="meta">{pending} Gmail {pending === 1 ? 'step waits' : 'steps wait'} for you in <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/review')}>Review</button> (pick a range that covers them).</div>}
      {d.actions.length === 0 ? <div className="empty">Nothing yet.</div> : d.actions.map((a) => <div key={a.id} className="item" style={{ opacity: a.status === 'undone' || a.status === 'dismissed' ? 0.55 : 1 }}>
        <span><b>{KIND[a.kind]}{a.kind === 'review' ? ': ' + (d.review_labels[a.value] || a.value) : a.value ? ' ' + a.value : ''}</b>{a.person ? ' · ' + a.person : ''}
          {a.subject && <> · <button className="lnk" style={{ padding: 0, minHeight: 0, textAlign: 'left' }} onClick={() => go('/thread/' + a.gmail_thread_id)}><Star id={a.gmail_thread_id} />{a.subject}</button></>}<br />
          <span className="meta">{fmtDate(Date.parse(a.created_at), true)} · “{a.instruction}” · {a.engine === 'ai' ? 'Claude: ' + a.reason : 'plain rule'}
            {a.status === 'undone' && ' · undone'}{a.status === 'dismissed' && ' · dismissed'}{a.status === 'proposed' && (a.outdated ? ' · ended: new mail came since' : ' · waiting in Review')}</span></span>
        {(a.status === 'done' || a.status === 'proposed') && <button className="lnk" onClick={() => post('/assistant/actions/' + a.id + '/undo', {}).then(setD).catch(fail)}>{a.status === 'proposed' ? 'Dismiss' : 'Undo'}</button>}
      </div>)}
    </div>
  </div>
}
