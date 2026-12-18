import React, { useEffect, useState } from 'react'
import { Rich, OpenItems, nameList, owners } from '../Rich.jsx'
import { api, post, fmtDate } from '../lib.js'
import { go } from '../App.jsx'
import { KeepPin } from '../KeyFacts.jsx'

// `pin`: {org} / {person} — each line gets 📌 to keep it in Key facts & links (R195).
export const List = ({ title, items, names, pin }) => !items?.length ? null
  : <div><b>{title}</b><ul>{items.map((x, i) => <li key={i}><Rich text={x} names={names} />{pin && <KeepPin owner={pin} text={x} />}</li>)}</ul></div>

// Where the account stands, written by Claude from the summaries of the customer's conversations of the last year
// (R168, D86). The saved summary shows at once; only conversations that changed since are read again.
// `first` (the customer's page) may write the first summary by itself; a Review card (`compact`) only updates a saved one.
export function CustomerBrief({ oid, name, compact, first }) {
  const [d, setD] = useState(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState(null)
  const [ask, setAsk] = useState(0)
  useEffect(() => {
    let live = true
    const url = '/orgs/' + oid + '/brief'
    setErr(null)
    ;(async () => {
      try {
        const v = await api(url)
        if (!live) return
        setD(v)
        if (!v.can_ask || (!ask && (v.limit || !(v.brief || first)))) return
        setBusy(true)
        const u = await post(url, ask ? { click: true } : { first: !!first })
        if (live) setD(u)
      } catch (e) { if (live) setErr(e.message) } finally { if (live) setBusy(false) }
    })()
    return () => { live = false }
  }, [oid, ask])
  if (!d) return err ? <div className="meta">{err}</div> : null
  if (!d.conversations && !d.brief) return null
  const b = d.brief
  const names = b && nameList([...(d.names || []), ...(b.people || []), ...owners(b.open_items)])
  const oi = b && <OpenItems key={oid} items={b.open_items} scope={'org-' + oid} names={names} />
  const title = compact
    ? <>Customer summary · <button className="lnk tight" onClick={() => go('/org/' + oid)}>{name || d.name}</button></>
    : 'Customer summary'
  return <div className={'brief' + (compact ? ' cust-brief' : ' card')} aria-label="Customer summary">
    <div className="meta"><b style={{ color: '#1A1631' }}>{title}</b> · {d.conversations} conversation{d.conversations === 1 ? '' : 's'} this year
      {b && ' · updated ' + fmtDate(Date.parse(d.updated_at), true)}
      {busy && <span role="status"> · {b ? `adding ${d.new} changed…` : 'reading the conversations…'}</span>}</div>
    {b && <>
      <div><b>Status:</b> <Rich text={b.status} names={names} /></div>
      {b.for_me && <div className="me"><b>For you:</b> <Rich text={b.for_me} names={names} /></div>}
      {compact ? <details><summary>More: open items, recent, facts, people</summary><div className="stack" style={{ gap: 8, marginTop: 6 }}>
        {oi}<List title="Recent" items={b.recent} names={names} />
        <List title="Key facts" items={b.facts} names={names} /><List title="People" items={b.people} names={names} /></div></details>
        : <>{oi}<List title="Recent" items={b.recent} names={names} />
          <List title="Key facts" items={b.facts} names={names} pin={{ org: oid }} /><List title="People" items={b.people} names={names} /></>}
    </>}
    {d.can_ask && !busy && <div className="row">
      <button className="btn2 small" onClick={() => setAsk(ask + 1)}>{b ? `Add ${d.new} changed conversation${d.new === 1 ? '' : 's'}` : 'Summarize the customer with Claude'}</button>
      <span className="meta">{d.limit ? "Today's Claude limit is reached (Claude usage): the summary waits for your click."
        : b ? '' : 'Reads the summaries of their conversations of the last year.'}</span></div>}
    {!b && !busy && d.ai_ready === false && <div className="meta">Add a Claude key for a customer summary.</div>}
    {err && <div className="row"><span className="err">{err}</span><button className="lnk" onClick={() => setAsk(ask + 1)}>Try again</button></div>}
  </div>
}
