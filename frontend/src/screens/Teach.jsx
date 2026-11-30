import React, { useEffect, useRef, useState } from 'react'
import Star from '../Star.jsx'
import { api, post, del, md } from '../lib.js'
import { go, Hint } from '../App.jsx'
import { MentionArea } from '../Mention.jsx'

// "Re: Fwd: Ask Paul" -> "Ask Paul"
export const cleanSubject = (s) => (s || '').replace(/^\s*((re|fwd?|fw|aw)\s*:\s*)+/i, '').trim()

// Link that opens the Teach AI dialog for a conversation (or one message: kind 'writing' = "how I write").
export function TeachButton({ subject, gmailThreadId, onSaved, className = 'lnk', kind = 'term', label = 'Teach AI', initialBody = '' }) {
  const [open, setOpen] = useState(false)
  return <>
    <button className={className} onClick={() => setOpen(true)}>{label}</button>
    {open && <TeachDialog initialKind={kind} initialTerm={kind === 'writing' ? '' : cleanSubject(subject)} initialBody={initialBody} gmailThreadId={gmailThreadId}
      onClose={() => setOpen(false)} onSaved={(t) => { setOpen(false); onSaved && onSaved(t) }} />}
  </>
}

export function TeachDialog({ initialKind = 'term', initialTerm = '', initialBody = '', initialAliases = '', gmailThreadId, onClose, onSaved }) {
  const [kind, setKind] = useState(initialKind)
  const [term, setTerm] = useState(initialTerm); const [body, setBody] = useState(initialBody); const [aliases, setAliases] = useState(initialAliases)
  const writing = kind === 'writing'
  const [known, setKnown] = useState(null); const [err, setErr] = useState(null); const [busy, setBusy] = useState(null)
  const touched = useRef(!!initialBody)
  useEffect(() => {
    if (writing || !term.trim()) { setKnown(null); return }
    const h = setTimeout(() => api('/teach/lookup?term=' + encodeURIComponent(term.trim())).then((k) => {
      setKnown(k)
      if (k.taught && !touched.current) { setBody(k.taught.body_md); setAliases(k.taught.aliases || '') }
    }).catch(() => setKnown(null)), 300)
    return () => clearTimeout(h)
  }, [term, writing])

  async function save() {
    setBusy('save'); setErr(null)
    try { onSaved(await post('/teach', { term, body_md: body, aliases: writing ? '' : aliases, gmail_thread_id: gmailThreadId, kind })) }
    catch (e) { setErr(e.message) } finally { setBusy(null) }
  }
  // Save what is written so far, then open the knowledge page: add files, folders and web pages, and let the AI write it.
  async function toSources() {
    setBusy('learn'); setErr(null)
    try {
      const t = body.trim() ? await post('/teach', { term, body_md: body, aliases, gmail_thread_id: gmailThreadId })
        : await post('/knowledge', { term })
      go('/knowledge/' + t.key)
    } catch (e) { setErr(e.message); setBusy(null) }
  }

  return <div className="overlay" role="dialog" aria-modal="true" aria-label="Teach the AI">
    <div className="modal">
      <div className="between"><h2 className="h2" style={{ fontSize: 17 }}>Teach the AI</h2><button className="btn2" onClick={onClose}>Close</button></div>
      <div className="row" role="radiogroup" aria-label="What to teach" style={{ fontSize: 13 }}>
        <label className="row" style={{ gap: 4 }}><input type="radio" checked={!writing} onChange={() => setKind('term')} /> About something</label>
        <label className="row" style={{ gap: 4 }}><input type="radio" checked={writing} onChange={() => setKind('writing')} /> How I write</label></div>
      {writing
        ? <Hint id="teach-writing">Tell the AI how you write replies. It uses every lesson in every draft it writes for you. Never changes Gmail.</Hint>
        : <Hint id="teach">Tell the AI what something is, in your words. It uses this in every brief and analysis that mentions it. Never changes Gmail.</Hint>}
      <div><label className="lbl" htmlFor="teach-term">{writing ? 'When does it apply (optional)' : 'What is it called'}</label>
        <input id="teach-term" className="inp" value={term} placeholder={writing ? 'e.g. Replies to customers' : 'e.g. Ask Paul'} onChange={(e) => setTerm(e.target.value)} /></div>
      {!writing && <div className="card" style={{ padding: '10px 12px' }}>
        <p className="cap">What the app already knows</p>
        {!known ? <div className="meta">—</div> : <div className="stack" style={{ gap: 4 }}>
          {known.taught ? <div className="meta">You taught it (v{known.taught.version}, {known.taught.updated_at?.slice(0, 10)}). Edit it below.
            {known.taught.page_version > 0 && <> Knowledge page: <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => go('/knowledge/' + known.taught.key)}>open (v{known.taught.page_version})</button></>}</div>
            : <div className="meta">You have not taught it yet.</div>}
          {known.topic ? <div className="meta">Learned topic: <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => go('/topic/' + known.topic.key)}>{known.topic.title}</button> ({known.topic.learned_at?.slice(0, 10)})</div>
            : <div className="meta">No learned topic yet.</div>}
          <div className="meta">{known.emails} email{known.emails === 1 ? '' : 's'} mention “{term.trim()}”.</div>
        </div>}
      </div>}
      <div><label className="lbl" htmlFor="teach-body">{writing ? 'What should the AI do' : 'What should the AI know'}</label>
        <MentionArea id="teach-body" className="ta" rows={7} value={body} onChange={(e) => { touched.current = true; setBody(e.target.value) }}
          placeholder={writing ? 'e.g. Never apologise for a delay; give the new date. Offer a 15-minute call when a customer is stuck. Keep it under 5 lines.'
            : "e.g. Ask Paul is our AI assistant inside Orcanos. It answers questions about a customer's QMS data. Rami owns it. Main selling point: …"} /></div>
      <div className="meta" style={{ fontSize: 12, lineHeight: 1.5 }}>
        {writing
          ? <><b>Put here:</b> how you write: tone, length, what to always or never say, by audience. <b>It will:</b> use it in every AI reply draft. </>
          : <><b>Put here:</b> what a name or term means: a product, customer, project, person, internal word. <b>It will:</b> use it in AI topic briefs and analyses that mention it. </>}
        <b>It won't:</b> move, keep or trash mail. For “keep emails from X in Inbox” or “X is junk”, add a rule in <b>Playbook → Sender rules</b> (email or domain → keep / junk / important / handled / trash).
      </div>
      {!writing && <div><label className="lbl" htmlFor="teach-aliases">Also called (optional)</label>
        <input id="teach-aliases" className="inp" value={aliases} placeholder="other names, comma-separated" onChange={(e) => setAliases(e.target.value)} /></div>}
      {err && <div className="err">{err}</div>}
      <div className="row" style={{ justifyContent: 'flex-end' }}>
        {!writing && <button className="btn2" disabled={!!busy || !term.trim()} onClick={toSources} title="Add files, folders and web pages; the AI writes a cited knowledge page">{busy === 'learn' ? 'Opening…' : 'Add sources (files, web) →'}</button>}
        <button className="btn" disabled={!!busy || (!writing && !term.trim()) || !body.trim()} onClick={save}>{busy === 'save' ? 'Saving…' : 'Save'}</button>
      </div>
    </div>
  </div>
}

// Playbook tab: everything you taught, edit or delete.
export function Taught() {
  const [items, setItems] = useState(null); const [edit, setEdit] = useState(null)
  const load = () => api('/teach').then(setItems)
  useEffect(() => { load() }, [])
  return <div className="stack">
    <Hint id="pb-taught">What you taught the AI with <b>Teach AI</b> (on any email). Terms go into briefs that mention them; <b>How I write</b> lessons go into every AI draft.</Hint>
    <div><button className="btn" onClick={() => setEdit({})}>Teach something new</button></div>
    {!items ? null : items.length === 0 ? <div className="empty">Nothing taught yet. Use <b>Teach AI</b> on an email.</div> :
      items.map((t) => <div key={t.key} className="card stack">
        <div className="between" style={{ alignItems: 'baseline' }}>
          <div>{t.kind === 'writing' && <span className="tag" style={{ marginRight: 6 }}>How I write</span>}{t.kind === 'writing' ? <b>{t.term}</b> : <button className="subj" onClick={() => go('/knowledge/' + t.key)}>{t.term}</button>}{t.aliases && <span className="meta"> · also {t.aliases}</span>}
            {t.page_version > 0 && <span className="tag" style={{ marginLeft: 6 }}>Knowledge page v{t.page_version}</span>}<div className="meta">v{t.version} · {t.updated_at?.slice(0, 10)}
            {t.gmail_thread_id && <> · <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => go('/thread/' + t.gmail_thread_id)}><Star id={t.gmail_thread_id} />from this email</button></>}</div></div>
          <div className="row"><button className="btn2" onClick={() => setEdit(t)}>Edit</button>
            <button className="lnk danger" onClick={() => del('/teach/' + t.key).then(load)}>Delete</button></div></div>
        <div className="md" dangerouslySetInnerHTML={{ __html: md(t.body_md) }} />
      </div>)}
    {edit && <TeachDialog initialKind={edit.kind || 'term'} initialTerm={edit.term || ''} initialBody={edit.body_md || ''} initialAliases={edit.aliases || ''} gmailThreadId={edit.gmail_thread_id}
      onClose={() => setEdit(null)} onSaved={() => { setEdit(null); load() }} />}
  </div>
}
