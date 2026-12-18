import React, { useEffect, useRef, useState } from 'react'
import { api, post, md, fmtDate } from '../lib.js'
import { useNav } from '../nav.jsx'
import { go, Loading } from '../App.jsx'
import { TeachButton } from './Teach.jsx'
import { RecipientInput } from '../Mention.jsx'
import { Addrs, LogoOf } from '../RecipLogo.jsx'
import { SourceTag, insertAt, sourceText, touch } from '../DataSources.jsx'

// A data source picked in the reply box (R214): its "Name: link" goes in at the cursor, the cursor after it
function addSource(s, ref, value, set) {
  const r = insertAt(ref.current, value, sourceText(s)); set(r.value)
  requestAnimationFrame(() => { const el = ref.current; if (el) { el.focus(); el.setSelectionRange(r.cursor, r.cursor); el.dataset.touched = '1' } })
}

const arr = (x) => { try { return Array.isArray(x) ? x : JSON.parse(x || '[]') } catch { return [] } }

// Move to Handled in the Send box: the last choice, kept in this browser
const MOVE = 'om-send-handled'
const lastMove = () => { try { return localStorage.getItem(MOVE) === '1' } catch { return false } }
const keepMove = (on) => { try { localStorage.setItem(MOVE, on ? '1' : '0') } catch { /* private window */ } }

// Can Move to Handled run after a send? Needs Gmail changes allowed (live) and a "0. Handled" label.
export const canMoveHandled = (status) => status?.mode !== 'live' || !!(status.gmail_can_write && status.live_writes_allowed && status.handled_label_id)
// The Inbox emails of a conversation now (the targets of Move to Handled). Read when the send box opens.
export const inboxNow = (gid, msgId) => post('/actions/preview', { items: [{ gmail_thread_id: gid, action: 'handled', eligible_message_id: msgId }] })
  .then((p) => p.items[0].targets).catch(() => [])
// Runs only after Gmail confirmed the send. Same preview, token and guard as Review; an email that was not there when the
// box opened stops it, so nothing unread is moved. Returns null when moved, else why not. (ReplyBox and Review cards.)
// Sends the one email the server stored and showed (its id + one-time token, D70). The only send call in the frontend:
// the Reply box's Send now and the Send now of a Review Send row both come here, each after the user's click on that email.
export const approveSend = (out) => post('/send/approve', { id: out.id, confirm_token: out.confirm_token })
export async function moveAfterSend(gid, msgId, inbox) {
  try {
    const p = await post('/actions/preview', { items: [{ gmail_thread_id: gid, action: 'handled', eligible_message_id: msgId }] })
    const now = p.items[0].targets
    if (now.some((x) => !inbox.includes(x))) return 'a new email arrived'
    if (!now.length) return 'nothing in it is in the Inbox any more'
    const it = (await post('/actions/execute', { batch_id: p.batch_id, confirm_token: p.confirm_token })).items[0]
    return it.result === 'done' ? null : it.result_detail || 'Gmail did not accept it'
  } catch (e) { return e.status && e.status < 500 ? e.message : 'no answer from the app. Check the conversation in Gmail' }
}

// Improve / Polish only (R198): how much the AI may change your words, the last choice kept in this browser
const AIMODE = 'om-draft-mode'
export const lastAiMode = () => { try { return localStorage.getItem(AIMODE) === 'polish' ? 'polish' : 'improve' } catch { return 'improve' } }
// The text you sent or saved as a Gmail draft, so the writing guide learns from your edits. Never blocks anything.
export const keepFinal = (rid, text, how) => { if (rid) post('/drafts/' + rid + '/final', { text, how }).catch(() => {}) }

// Formatting in the reply box (R: replies are HTML): marks in the text, the server turns them into HTML when it sends.
// fmtWrap puts a mark around the selection; fmtList starts the selected lines with "- ". fmtShow = the same look in the Send box.
function fmtWrap(el, value, set, mark) {
  if (!el) return
  const a = el.selectionStart, b = el.selectionEnd, sel = value.slice(a, b) || 'text'
  set(value.slice(0, a) + mark + sel + mark + value.slice(b))
  requestAnimationFrame(() => { el.focus(); el.setSelectionRange(a + mark.length, a + mark.length + sel.length) })
}
function fmtList(el, value, set) {
  if (!el) return
  const a = value.lastIndexOf('\n', el.selectionStart - 1) + 1, b = el.selectionEnd
  const block = value.slice(a, b).split('\n').map((l) => /^\s*[-•]\s/.test(l) ? l.replace(/^\s*[-•]\s+/, '') : '- ' + l).join('\n')
  set(value.slice(0, a) + block + value.slice(b))
  requestAnimationFrame(() => { el.focus(); el.setSelectionRange(a, a + block.length) })
}
const esc = (t) => t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
export const fmtShow = (t) => esc(t || '').replace(/\*\*(\S(?:.*?\S)?)\*\*/g, '<b>$1</b>').replace(/__(\S(?:.*?\S)?)__/g, '<u>$1</u>')
  .replace(/(^|[^\w*])\*(\S(?:[^*\n]*?\S)?)\*(?![\w*])/g, '$1<i>$2</i>').replace(/^[ \t]*[-•][ \t]+/gm, '• ')
// Paste from Word / Gmail / a web page keeps its formatting: the clipboard's HTML becomes the same marks
function htmlToMarks(src) {
  const doc = new DOMParser().parseFromString(src, 'text/html')
  const walk = (n) => {
    if (n.nodeType === 3) return n.nodeValue.replace(/\s+/g, ' ')
    if (n.nodeType !== 1) return ''
    const tag = n.tagName.toLowerCase(); if (['style', 'script', 'head', 'title', 'meta'].includes(tag)) return ''
    const st = n.getAttribute('style') || ''
    let t = [...n.childNodes].map(walk).join('')
    if (tag === 'br') return '\n'
    const wrap = (m) => { const x = t.trim(); return x ? t.replace(x, m + x + m) : t }
    if (tag === 'b' || tag === 'strong' || /font-weight:\s*(bold|[6-9]00)/i.test(st)) t = wrap('**')
    if (tag === 'i' || tag === 'em' || /font-style:\s*italic/i.test(st)) t = wrap('*')
    if (tag === 'u' || /text-decoration[^;]*underline/i.test(st)) t = wrap('__')
    if (tag === 'a') { const h = n.getAttribute('href') || ''; if (/^https?:/i.test(h) && !t.includes(h)) t = t.trim() + ' (' + h + ')' }
    if (tag === 'li') return '\n- ' + t.trim()
    if (/^(p|div|h[1-6]|ul|ol|tr|blockquote)$/.test(tag)) return '\n' + t + '\n'
    return t
  }
  return walk(doc.body).replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').replace(/^\n+|\n+$/g, '')
}
function pasteFmt(e, value, set) {
  const h = e.clipboardData?.getData('text/html'); if (!h) return
  e.preventDefault()
  const el = e.target, a = el.selectionStart, b = el.selectionEnd, add = htmlToMarks(h)
  set(value.slice(0, a) + add + value.slice(b))
  requestAnimationFrame(() => el.setSelectionRange(a + add.length, a + add.length))
}
function FmtBar({ el, value, set, disabled }) {
  const b = (label, title, fn, style) => <button type="button" className="btn2 fmt" title={title} aria-label={title} disabled={disabled} style={{ minWidth: 34, padding: '2px 8px', ...style }}
    onMouseDown={(e) => e.preventDefault()} onClick={fn}>{label}</button>
  return <div className="row" style={{ gap: 4 }}>
    {b('B', 'Bold', () => fmtWrap(el.current, value, set, '**'), { fontWeight: 700 })}
    {b('I', 'Italic', () => fmtWrap(el.current, value, set, '*'), { fontStyle: 'italic' })}
    {b('U', 'Underline', () => fmtWrap(el.current, value, set, '__'), { textDecoration: 'underline' })}
    {b('• List', 'Bullet list', () => fmtList(el.current, value, set))}
    <span className="meta">Sent as formatted email: **bold**, *italic*, __underline__, "- " list.</span></div>
}

const size = (n) => n < 1048576 ? Math.max(1, Math.round(n / 1024)) + ' KB' : (n / 1048576).toFixed(1) + ' MB'

// The reply box of one conversation (conversation page and Review card): type it yourself or let the AI write it, then
// send it or save it as a Gmail draft. Both show the exact email first and wait for the user's click (D70, D31).
// What you type is kept per conversation: closing the card and Back bring it back. `pre` keeps the field ids unique.
export function ReplyBox({ d, status, reload, pre = '', onMoved, start, forward, children }) {
  const t = d.thread; const gid = t.gmail_thread_id
  const lastIn = [...d.messages].reverse().find((m) => m.direction === 'in')
  const starter = `Hi ${(lastIn?.from_name || '').split(' ')[0]},\n\n\n\nBest,\nZohar`
  const [draft, setDraft] = useNav('draft:' + gid, starter); const [replyAll, setReplyAll] = useNav('all:' + gid, false)
  const [toEdit, setToEdit] = useNav('toline:' + gid, null);   // null = as the email asks; a list = changed by the user (R124)
  const [addCc, setAddCc] = useNav('cc:' + gid, [])
  const [ccEdit, setCcEdit] = useNav('ccline:' + gid, null)   // null = Cc as Reply all brings it (+ added); a list = the whole Cc line as you changed it (R224)
  const [ask, setAsk] = useNav('ask:' + gid, ''); const [people, setPeople] = useNav('people:' + gid, false)
  const [prev, setPrev] = useState(null); const [writing, setWriting] = useState(false); const [engine, setEngine] = useState(null)
  const [preview, setPreview] = useState(null); const [out, setOut] = useState(null)
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(null); const [saved, setSaved] = useState(false)
  const [inbox, setInbox] = useState([]); const [move, setMove] = useState(false)   // Send box: Move to Handled
  const [aiNote, setAiNote] = useState('')   // the AI's note to you, never in the email
  const [asking, setAsking] = useState(false)   // Send… is reading the conversation from Gmail: say so on the button
  // Forward (D74): own text and people, so switching never mixes them with the reply
  const [mode, setMode] = useNav('mode:' + gid, start || 'reply'); const [note, setNote] = useNav('fnote:' + gid, '')
  const [fwdTo, setFwdTo] = useNav('fto:' + gid, []); const [fwdCc, setFwdCc] = useNav('fcc:' + gid, [])
  const [which, setWhich] = useNav('fid:' + gid, ''); const [skip, setSkip] = useState([]); const box = useRef(null)
  const draftEl = useRef(null); const noteEl = useRef(null)
  // Learning (R198): the AI draft's id, your comment on it, Improve / Polish only
  const [rid, setRid] = useNav('rid:' + gid, null); const [comment, setComment] = useNav('cmt:' + gid, '')
  const [aiMode, setAiModeS] = useState(lastAiMode)
  const setAiMode = (m) => { setAiModeS(m); try { localStorage.setItem(AIMODE, m) } catch { /* private window */ } }
  useEffect(() => { if (start) setMode(start) }, [start])
  useEffect(() => { if (forward) { setMode('fwd'); setWhich(forward.id); box.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }) } }, [forward])
  if (!d.messages.length) return null
  const fwd = mode === 'fwd' || !lastIn
  const newest = [...d.messages].reverse(); const fwdId = newest.some((m) => m.gmail_message_id === which) ? which : newest[0].gmail_message_id
  const me = (status?.email || '').toLowerCase()
  const mainTo = (lastIn?.reply_to || lastIn?.from_email || '').toLowerCase()
  const to = toEdit || [mainTo]
  // Back to just the sender = not changed. The untouched greeting loses the sender's name once they are not in To.
  function setTo(v) {
    const same = v.length === 1 && v[0].toLowerCase() === mainTo
    const plain = starter.replace(/^Hi [^,]*,/, 'Hi,')
    const kept = v.some((e) => [mainTo, lastIn.from_email.toLowerCase()].includes(e.toLowerCase()))
    if (draft === starter || draft === plain) setDraft(kept ? starter : plain)
    setToEdit(same ? null : v)
  }
  const baseCc = replyAll && lastIn ? [...new Set([...arr(lastIn.to_emails), ...arr(lastIn.cc_emails)].map((e) => e.toLowerCase()))]
    .filter((e) => e !== me && e !== mainTo && !to.some((x) => x.toLowerCase() === e)) : []
  // The Cc box shows everyone who gets Cc, not only who you added (R224). Removing one of Reply all's people sends the whole
  // line as typed: reply_all off + extra_cc = the list (the Reply all choice itself stays).
  const ccLine = ccEdit || [...baseCc, ...addCc.filter((e) => !baseCc.includes(e.toLowerCase()))]
  function setCc(v) {
    const low = v.map((e) => e.toLowerCase())
    if (baseCc.every((e) => low.includes(e))) { setCcEdit(null); setAddCc(v.filter((e) => !baseCc.includes(e.toLowerCase()))) }
    else setCcEdit(v)
  }
  const who = ccEdit ? { reply_all: false, to: toEdit, extra_cc: ccEdit } : { reply_all: replyAll, to: toEdit, extra_cc: addCc }
  const off = writing || busy || (fwd ? !fwdTo.length : !draft.trim() || !to.length)

  async function writeIt() {
    if (writing || !to.length) return
    setWriting(true); setMsg(null); setSaved(false)
    try {
      const r = await post('/drafts/write', { gmail_thread_id: gid, instruction: ask.trim() || 'Answer what they asked.', mode: aiMode, ...who })
      setPrev(draft); setDraft(r.body); setAiNote(r.note || ''); setEngine(r.engine); setRid(r.engine === 'template' ? null : r.request_id); setComment('')
    } catch (e) { setMsg({ error: e.message }) } finally { setWriting(false) }
  }
  async function rewrite() {
    if (writing || !rid || !comment.trim()) return
    setWriting(true); setMsg(null); setSaved(false)
    try {
      const r = await post('/drafts/revise', { request_id: rid, comment: comment.trim(), text: draft, mode: aiMode, ...who })
      setPrev(draft); setDraft(r.body); setAiNote(r.note || ''); setEngine(r.engine); setRid(r.request_id); setComment('')
    } catch (e) { setMsg({ error: e.message }) } finally { setWriting(false) }
  }
  async function makeDraft() {
    setMsg(null); setBusy(true)
    try {
      const p = await post('/actions/preview', { items: [{ gmail_thread_id: gid, action: 'reply', eligible_message_id: lastIn.gmail_message_id, draft_body: draft, ...who }] })
      setPreview({ ...p, text: draft })
    } catch (e) { setMsg({ error: e.message }) } finally { setBusy(false) }
  }
  async function run() {
    setBusy(true)
    try {
      const r = await post('/actions/execute', { batch_id: preview.batch_id, confirm_token: preview.confirm_token })
      const done = r.items[0].result === 'done'; setSaved(done)
      if (done) keepFinal(rid, preview.text, 'draft')
      setMsg(done ? { ok: 'Draft saved in Gmail. Open Gmail to read and send it.' } : { error: r.items[0].result_detail })
    } catch (e) { setMsg({ error: e.message }) } finally { setPreview(null); setBusy(false) }
  }
  // Send (D70): the box shows what the server stored, and exactly that goes out
  const handledPreview = () => post('/actions/preview', { items: [{ gmail_thread_id: gid, action: 'handled', eligible_message_id: lastIn.gmail_message_id }] })
  const canMove = canMoveHandled(status)
  const fwdPreview = (leave) => post('/send/preview', { gmail_thread_id: gid, parent_id: fwdId, body: note, to: fwdTo, extra_cc: fwdCc, forward: true, skip: leave })
  // Ticking an attachment makes a new preview with its own token: what is shown is always what is stored
  async function tick(f) {
    const leave = f.on ? [...skip, f.id] : skip.filter((x) => x !== f.id)
    setBusy(true)
    try { const p = await fwdPreview(leave); setSkip(leave); setOut(p) } catch (e) { setOut(null); setMsg({ error: e.message }) } finally { setBusy(false) }
  }
  async function askSend() {
    setMsg(null); setBusy(true); setAsking(true); setMove(lastMove()); setInbox([]); setSkip([])
    try {
      // The Inbox emails there are now: only these may move after the send. A failure here never blocks sending.
      // One call after the other: the server shares one database connection. Mail that arrives between them stops the send.
      const p = fwd ? await fwdPreview([]) : await post('/send/preview', { gmail_thread_id: gid, parent_id: lastIn.gmail_message_id, body: draft, ...who })
      const h = lastIn && await handledPreview().catch(() => null)
      setInbox(h?.items[0].targets || []); setOut(p)
    }
    catch (e) { setMsg({ error: e.message }) } finally { setBusy(false); setAsking(false) }
  }
  const moveToHandled = () => moveAfterSend(gid, lastIn.gmail_message_id, inbox)
  async function sendNow() {
    setBusy(true)
    try {
      const r = await approveSend(out)
      if (r.status === 'sent') { 
        if (out.forward) { setNote(''); setFwdTo([]); setFwdCc([]) }
        else { keepFinal(rid, draft, 'sent'); setDraft(''); setPrev(null); setAsk(''); setToEdit(null); setAddCc([]); setSaved(false); setRid(null); setComment('') }
        const ok = (out.forward ? 'Forwarded to ' : 'Sent to ') + [...r.to, ...r.cc].join(', ') + '.'
        const go = move && canMove && inbox.length > 0   // ticked and shown
        const why = go ? await moveToHandled() : null; const moved = go && !why
        setMsg({ ok: moved ? ok + ' Moved to 0. Handled.' : ok, error: why && 'The email was sent, but Move to Handled did not finish: ' + why + (/[.!?]$/.test(why) ? '' : '.') })
        reload().catch(() => {}); if (moved) onMoved?.(ok + ' Moved to 0. Handled.') }
      else setMsg({ error: r.detail })
    } catch (e) { setMsg({ error: e.status && e.status < 500 ? e.message : 'No answer from the app, so the email may or may not have been sent. Look in Gmail Sent before you send it again.' }) }
    finally { setOut(null); setBusy(false) }
  }
  const link = { padding: 0, minHeight: 0 }

  return <div ref={box} className="card stack replybox" style={{ gap: 10 }}>
    <div className="between" style={{ alignItems: 'center' }}><p className="cap">{fwd ? 'Forward' : 'Reply'}</p>
      <div className="row" style={{ fontSize: 13 }}>
        {lastIn && <><label className="row" style={{ gap: 4 }}><input type="radio" name={pre + 'all'} checked={!fwd && !replyAll} disabled={busy || writing} onChange={() => { setMode('reply'); setReplyAll(false); setCcEdit(null); setMsg(null) }} /> Reply</label>
        <label className="row" style={{ gap: 4 }}><input type="radio" name={pre + 'all'} checked={!fwd && replyAll} disabled={busy || writing} onChange={() => { setMode('reply'); setReplyAll(true); setCcEdit(null); setMsg(null) }} /> Reply all</label></>}
        <label className="row" style={{ gap: 4 }}><input type="radio" name={pre + 'all'} checked={fwd} disabled={busy || writing} onChange={() => { setMode('fwd'); setMsg(null) }} /> Forward</label></div></div>
    {fwd && <>
      {newest.length > 1 && <div className="recip-row"><label className="lbl" htmlFor={pre + 'fwd-which'}>Email</label>
        <select id={pre + 'fwd-which'} className="sel" style={{ minWidth: 0, maxWidth: '100%' }} value={fwdId} onChange={(e) => setWhich(e.target.value)}>
          {newest.map((m, i) => <option key={m.gmail_message_id} value={m.gmail_message_id}>{(m.direction === 'out' ? 'You' : m.from_name || m.from_email) + ' · ' + fmtDate(m.internal_ms, true) + (i ? '' : ' (newest)')}</option>)}</select></div>}
      <div className="recip-row"><label className="lbl" htmlFor={pre + 'fwd-to'}>To</label>
        <RecipientInput id={pre + 'fwd-to'} value={fwdTo} onChange={setFwdTo} exclude={fwdCc} placeholder="Name, email or @…" /></div>
      <div className="recip-row"><label className="lbl" htmlFor={pre + 'fwd-cc'}>Cc</label>
        <RecipientInput id={pre + 'fwd-cc'} value={fwdCc} onChange={setFwdCc} exclude={fwdTo} placeholder="Name, email or @…" /></div>
      <div className="row ds-tags"><SourceTag gid={gid} disabled={busy} onPick={(s) => addSource(s, noteEl, note, setNote)} /></div>
      <textarea ref={noteEl} id={pre + 'fwd-note'} className="ta" rows={4} dir="auto" aria-label="Your note" value={note} placeholder="Add a note (optional)" onChange={(e) => setNote(e.target.value)} onClick={touch} onKeyUp={touch} />
      <div className="meta">The email is added below your note as plain text, with its attachments. You see all of it before it goes out.</div>
    </>}
    {!fwd && <>
    <div className="meta" style={{ overflowWrap: 'anywhere' }}>{toEdit ? (to.length ? <>To: <Addrs emails={to} /></> : <span className="err">Add someone to To.</span>) : <>To: <LogoOf email={mainTo} />{lastIn.from_name} &lt;{mainTo}&gt;</>}{ccLine.length ? <> · Cc: <Addrs emails={ccLine} /></> : ''}
      {!people && <> · <button className="lnk" style={link} onClick={() => setPeople(true)}>Change To / Cc{ccLine.length ? ` (${ccLine.length} in Cc)` : ''}</button></>}</div>
    {people && <>
      <div className="recip-row"><label className="lbl" htmlFor={pre + 'add-to'}>To</label>
        <RecipientInput id={pre + 'add-to'} value={to} onChange={setTo} exclude={addCc} placeholder="Name, email or @…" /></div>
      <div className="recip-row"><label className="lbl" htmlFor={pre + 'add-cc'}>Cc</label>
        <RecipientInput id={pre + 'add-cc'} value={ccLine} onChange={setCc} exclude={to} placeholder="Name, email or @…" /></div></>}
    <div className="row" style={{ gap: 8 }}>
      <input id={pre + 'ask'} className="inp" style={{ flex: '1 1 260px', width: 'auto', minWidth: 0 }} value={ask} aria-label="What should the AI reply say?" onChange={(e) => setAsk(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter') writeIt() }} placeholder="Optional: tell the AI what to say, e.g. yes, Tuesday 10am works" />
      <select className="sel" style={{ minWidth: 0 }} aria-label="How much the AI may change your words" value={aiMode} disabled={writing} onChange={(e) => setAiMode(e.target.value)}
        title="Improve: rewrites your text into the best email for what you want. Polish only: keeps your words, fixes English.">
        <option value="improve">Improve</option><option value="polish">Polish only</option></select>
      <button className="btn2" onClick={writeIt} disabled={writing || busy || !to.length}>{writing ? 'Writing…' : '✨ Write with AI'}</button>
      {prev !== null && !writing && <button className="lnk" onClick={() => { setDraft(prev); setPrev(null); setSaved(false) }}>Undo AI text</button>}</div>
    {engine === 'template' && <div className="meta">No AI key set: a plain template. Edit it below.</div>}
    {rid && <div className="stack" style={{ gap: 4 }}><div className="row" style={{ gap: 8 }}>
      <input id={pre + 'comment'} className="inp" style={{ flex: '1 1 260px', width: 'auto', minWidth: 0 }} value={comment} aria-label="Comment on this draft" onChange={(e) => setComment(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter') rewrite() }} placeholder="Comment on this draft, e.g. less accusatory, shorter" disabled={writing} />
      <button className="btn2" onClick={rewrite} disabled={writing || busy || !comment.trim()}>{writing ? 'Writing…' : 'Rewrite'}</button></div>
      <div className="meta">Your comments and edits teach your <button className="lnk" style={link} onClick={() => go('/playbook?tab=guide')}>writing guide</button>. Nothing changes there until you accept it.</div></div>}
    <div className="row ds-tags"><SourceTag gid={gid} disabled={writing || busy} onPick={(s) => addSource(s, draftEl, draft, (v) => { setDraft(v); setSaved(false) })} /></div>
    <FmtBar el={draftEl} value={draft} set={(v) => { setDraft(v); setSaved(false) }} disabled={writing || busy} />
    <textarea ref={draftEl} id={pre + 'draft'} className="ta" rows={9} dir="auto" aria-label="Your reply" value={draft} disabled={writing} placeholder="Write your reply"
      onChange={(e) => { setDraft(e.target.value); setSaved(false) }} onPaste={(e) => pasteFmt(e, draft, (v) => { setDraft(v); setSaved(false) })} onClick={touch} onKeyUp={touch} />
    {aiNote && !writing && <div className="meta ai-note" id={pre + 'ai-note'}>AI note to you (not in the email): {aiNote}</div>}
    </>}
    {!fwd && status?.mode === 'live' && !status?.gmail_can_draft && <div className="meta">Drafts are not allowed yet. <button className="lnk" style={link} onClick={() => go('/settings')}>Settings → Allow drafts</button></div>}
    {status?.mode === 'live' && !status?.gmail_can_send && <div className="meta">Sending from here is off. <button className="lnk" style={link} onClick={() => go('/settings')}>Settings → Allow sending</button></div>}
    {msg?.ok && <div className="ok">{msg.ok}</div>}{msg?.error && <div className="err">{msg.error}</div>}
    {!fwd && saved && <div><TeachButton subject={t.subject} gmailThreadId={gid} onSaved={reload} className="btn2" kind="writing" label="Teach the AI from this reply" /></div>}
    <div className="row">
      {status?.gmail_can_send && <button className="btn" onClick={askSend} disabled={off}>{asking ? 'Getting it ready…' : 'Send…'}</button>}
      {!fwd && <button className={status?.gmail_can_send ? 'btn2' : 'btn'} onClick={makeDraft} disabled={off}>Save as Gmail draft</button>}
      {children?.(setMsg)}</div>
    {!fwd && d.tone && <details><summary className="meta" style={{ cursor: 'pointer' }}>Your tone and style (Playbook)</summary><div className="md" dangerouslySetInnerHTML={{ __html: md(d.tone) }} /></details>}
    {out && <div className="overlay" role="dialog" aria-modal="true" aria-label={out.forward ? 'Forward this email?' : 'Send this email?'}><div className="modal">
      <h2 className="h2">{out.forward ? 'Forward this email?' : 'Send this email?'}</h2>
      <div style={{ overflowWrap: 'anywhere' }}>
        <div className="txt"><b>From:</b> {out.from}</div>
        <div className="txt" id="send-to"><b>To ({out.to.length}):</b> <Addrs emails={out.to} /></div>
        {out.cc.length > 0 && <div className="txt" id="send-cc"><b>Cc ({out.cc.length}):</b> <Addrs emails={out.cc} /></div>}
        <div className="txt"><b>Subject:</b> {out.subject}</div></div>
      {out.goes_elsewhere && <div className="warnbox">{out.sender} asked for replies at another address: {out.reply_to}. Check that this is right.</div>}
      {out.sender_left_out && <div className="warnbox">{out.sender}, who wrote the email you answer, will not get this.</div>}
      {out.has_draft && <div className="warnbox">This conversation also has a draft in Gmail. It stays there; delete it in Gmail if you no longer need it.</div>}
      <div className="body" id="send-body" style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere', maxHeight: '45vh', overflowY: 'auto' }} dangerouslySetInnerHTML={{ __html: fmtShow(out.body) }} />
      {out.forward && out.files.length > 0 && <div id="send-files"><div className="txt"><b>Attachments ({out.files.filter((f) => f.on).length} of {out.files.length}):</b></div>
        {out.files.map((f) => <label key={f.id} className="row" style={{ gap: 6, flexWrap: 'nowrap', overflowWrap: 'anywhere' }}><input type="checkbox" checked={f.on} disabled={busy} onChange={() => tick(f)} /><span style={{ minWidth: 0 }}>{f.name} <span className="meta">{size(f.size)}</span></span></label>)}</div>}
      {out.too_big && <div className="warnbox">The attachments are too big for one email (18 MB at most). Untick some, or forward it in Gmail.</div>}
      {inbox.length > 0 && <div><label className="row" style={{ gap: 6 }}><input id={pre + 'send-handled'} type="checkbox" checked={move && canMove} disabled={busy || !canMove} onChange={(e) => { setMove(e.target.checked); keepMove(e.target.checked) }} /> Move to Handled</label>
        <div className="meta">{canMove ? `After it is sent, ${inbox.length === 1 ? 'the Inbox email' : `all ${inbox.length} Inbox emails`} of this conversation ${inbox.length === 1 ? 'goes' : 'go'} to 0. Handled in Gmail.` : 'To use this, Settings needs Allow Gmail changes, the ALLOW switch on, and a “0. Handled” label in Gmail.'}</div></div>}
      <div className="meta">It goes out as soon as you click Send now, and it can’t be taken back.</div>
      <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn2" disabled={busy} onClick={() => setOut(null)}>Back</button><button className="btn" disabled={busy || out.too_big} onClick={sendNow}>{busy ? 'Sending…' : 'Send now'}</button></div>
    </div></div>}
    {preview && <div className="overlay" role="dialog" aria-modal="true" aria-label="Save this draft in Gmail?"><div className="modal">
      <h2 className="h2">Save this draft in Gmail?</h2>
      <div className="meta" style={{ wordBreak: 'break-all' }}>{preview.items[0].description}</div>
      <div className="body" style={{ whiteSpace: 'pre-wrap' }} dangerouslySetInnerHTML={{ __html: fmtShow(preview.text) }} />
      <div className="row" style={{ justifyContent: 'flex-end' }}><button className="btn2" disabled={busy} onClick={() => setPreview(null)}>Back</button><button className="btn" disabled={busy} onClick={run}>Save draft</button></div>
    </div></div>}
  </div>
}

// Review card: loads the conversation when Reply is clicked
export function ReplyPanel({ gid, status, onMoved, start }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const load = () => api('/threads/' + encodeURIComponent(gid)).then(setD)
  useEffect(() => { load().catch(setErr) }, [gid])
  return d ? <ReplyBox d={d} status={status} reload={load} onMoved={onMoved} start={start} pre={'r-' + gid + '-'} /> : <Loading err={err} />
}
