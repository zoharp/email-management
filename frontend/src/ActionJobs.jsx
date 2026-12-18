import React from 'react'
import { dismissAction, undoActions, useActionJobs } from './actionJobs.js'
import { go } from './nav.jsx'

const count = (k) => `${k} action${k === 1 ? '' : 's'}`

// Small messages while approved actions run, and when all went well (inside .toasts, TopicJobs.jsx)
export function ActionToasts() {
  return useActionJobs().filter((j) => j.state !== 'problem').map((j) => <div key={j.id} className={'toast ' + (['done', 'undone'].includes(j.state) ? 'ok' : 'busy')}>
    {j.state === 'running' && <><span className="spin" aria-hidden="true" /><span>Running {count(j.items.length)}…</span></>}
    {j.state === 'done' && <><button className="toastbtn" onClick={() => { dismissAction(j.id); go('/activity') }}>Done: {j.done} of {j.items.length} · <u>Activity</u></button>
      {j.done > 0 && j.batch && <button className="toastbtn" onClick={() => undoActions(j.id)}><u>Undo</u></button>}
      <button className="toastx" aria-label="Dismiss message" onClick={() => dismissAction(j.id)}>✕</button></>}
    {j.state === 'undoing' && <><span className="spin" aria-hidden="true" /><span>Undoing…</span></>}
    {j.state === 'undone' && <><span>Undone. The conversations are back as they were.</span>
      <button className="toastx" aria-label="Dismiss message" onClick={() => dismissAction(j.id)}>✕</button></>}
  </div>)
}

// Something did not run: a window on whatever screen is open, one batch at a time
export function ActionProblem() {
  const j = useActionJobs().find((x) => x.state === 'problem')
  if (!j) return null
  const close = () => dismissAction(j.id)
  return <div className="overlay" style={{ zIndex: 40 }} role="alertdialog" aria-modal="true" aria-label="Actions not completed">
    <div className="modal">
      <h2 className="h2" style={{ fontSize: 17 }}>{j.title || 'Some actions were not completed'}</h2>
      {j.error && <div className="err">{j.error}</div>}
      {j.done > 0 && <div className="meta">Done: {j.done} of {j.items.length}.</div>}
      {j.rows.map((i) => <div key={i.id} className="card" style={{ padding: '10px 12px' }}>
        <div className="between" style={{ alignItems: 'center' }}><b>{i.subject || '(no subject)'}</b><span className="tag">{i.label}</span></div>
        {i.why && <div className="meta" style={{ marginTop: 4, overflowWrap: 'anywhere' }}>{i.why}</div>}
      </div>)}
      <div className="meta">{j.title ? 'Nothing is tried again by itself. Activity has Undo on each action.' : 'Nothing is tried again by itself. Open Review to check these and approve them again.'}</div>
      <div className="row" style={{ justifyContent: 'flex-end' }}>
        <button className="btn2" onClick={() => { close(); go('/activity') }}>Activity</button>
        <button className="btn2" onClick={() => { close(); go('/review') }}>Open Review</button>
        <button className="btn" autoFocus onClick={close}>Close</button></div>
    </div>
  </div>
}
