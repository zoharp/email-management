import React, { useEffect, useState } from 'react'
import { api, fmtDate } from './lib.js'
import { go, Hint } from './App.jsx'
import { addFacts } from './KeyFacts.jsx'
import { SourceMark } from './DataSources.jsx'

// Links found in mail (R213): plain reading of the saved email text, no Claude. A conversation's links sit in its summary;
// a company or person page has a Links box (last 30 days, or All time).

const short = (url) => {
  try {
    const u = new URL(url)
    const p = (u.pathname + u.search).replace(/\/$/, '')
    return u.hostname.replace(/^www\./, '') + (p.length > 38 ? p.slice(0, 36) + '…' : p)
  } catch { return url }
}

function LinkPin({ owner, x }) {
  const [done, setDone] = useState(false)
  return <button type="button" className={'kf-pin' + (done ? ' on' : '')} title={done ? 'Kept in Key facts & links' : 'Keep in Key facts & links'}
    aria-label={done ? 'Kept in Key facts and links' : 'Keep in Key facts and links'}
    onClick={() => !done && addFacts(owner, [{ text: x.label || short(x.url), url: x.url }]).then(() => setDone(true)).catch(() => {})}>{done ? '✓' : '📌'}</button>
}

function Row({ x, owner, thread, gid }) {
  const meta = [x.who || (x.quoted ? 'in quoted text' : ''), x.last_ms && fmtDate(thread ? x.first_ms : x.last_ms), x.count > 1 && `${x.count} emails`].filter(Boolean).join(' · ')
  return <li className="lk-row">
    <a href={x.url} target="_blank" rel="noopener noreferrer" title={x.url}>{x.label || short(x.url)}</a>
    {x.label && <span className="lk-host"> {x.host}</span>}
    {owner && <LinkPin owner={owner} x={x} />}
    <SourceMark url={x.url} label={x.label} gid={gid || x.gmail_thread_id} />
    <div className="meta">{meta}{!thread && x.gmail_thread_id && <> · <button className="lnk tight" onClick={() => go('/thread/' + x.gmail_thread_id)}>{x.subject || '(no subject)'}</button></>}</div>
  </li>
}

// Links in signatures / footers (in 3+ emails, social pages): folded away.
const Footer = ({ items, owner, thread, gid }) => !items.length ? null
  : <details className="lk-foot"><summary className="meta">In signatures and footers ({items.length})</summary>
    <ul>{items.map((x) => <Row key={x.url} x={x} owner={owner} thread={thread} gid={gid} />)}</ul></details>

// Inside the conversation summary (Brief.jsx): every link of the conversation, first written first.
export function ThreadLinks({ gid }) {
  const [d, setD] = useState(null)
  useEffect(() => { let live = true; setD(null); api('/threads/' + encodeURIComponent(gid) + '/links').then((v) => live && setD(v)).catch(() => {}); return () => { live = false } }, [gid])
  const all = d?.links || []
  if (!all.length) return null
  const ls = all.filter((x) => !x.footer); const foot = all.filter((x) => x.footer)
  return <details className="lk" open={ls.length > 0 && ls.length <= 4} aria-label="Links">
    <summary>Links ({ls.length}{foot.length ? ` + ${foot.length} in signatures` : ''})</summary>
    <ul>{ls.map((x) => <Row key={x.url} x={x} thread gid={gid} />)}</ul><Footer items={foot} thread gid={gid} /></details>
}

// Company / person page: owner = {org: id} or {person: id}.
export function LinksBox({ owner, name }) {
  const [days, setDays] = useState(30); const [d, setD] = useState(null); const [all, setAll] = useState(false)
  const url = (owner.org ? '/orgs/' + owner.org : '/people/' + owner.person) + '/links?days=' + days
  useEffect(() => { let live = true; setD(null); api(url).then((v) => live && setD(v)).catch(() => live && setD({ links: [], err: true })); return () => { live = false } }, [url])
  const ls = (d?.links || []).filter((x) => !x.footer); const foot = (d?.links || []).filter((x) => x.footer)
  const shown = all ? ls : ls.slice(0, 8)
  return <div className="card lk" aria-label="Links in mail">
    <div className="between"><p className="cap">Links in mail <Hint id="links">Every web link in mail {owner.org ? 'with' : 'from and to'} {name || 'them'}, newest first, found without AI (no cost). <b>30 days</b> or <b>All time</b>. 📌 keeps a link in Key facts &amp; links; <b>＋ Source</b> saves it as a data source you can add to any email. Links repeated in their signatures are folded under <b>In signatures and footers</b>; links from your own signature are not listed; unsubscribe and tracking links are left out.</Hint></p>
      <div className="layoutsw" role="group" aria-label="Links from">
        <button type="button" aria-pressed={days === 30} onClick={() => setDays(30)}>30 days</button>
        <button type="button" aria-pressed={days === 0} onClick={() => setDays(0)}>All time</button></div></div>
    {!d ? <div className="meta">Reading…</div> : !ls.length && !foot.length
      ? <div className="empty">{d.err ? 'Could not read the links.' : `No links in mail ${name ? 'with ' + name + ' ' : ''}${days ? 'in the last 30 days' : 'yet'}.`}</div>
      : <><ul>{shown.map((x) => <Row key={x.url} x={x} owner={owner} />)}</ul>
        {ls.length > shown.length && <button className="lnk" onClick={() => setAll(true)}>Show all {ls.length}</button>}
        <Footer items={foot} owner={owner} />
        {d.total > ls.length && <div className="meta">Newest {ls.length} of {d.total}.</div>}</>}
  </div>
}
