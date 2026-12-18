import React, { useEffect, useState } from 'react'
import { Rich, nameList, owners } from '../Rich.jsx'
import { api, post, fmtDate } from '../lib.js'
import { List } from './CustomerBrief.jsx'

// Deal tab of a prospect (R207, D100): what is sold, the terms on the table now, and how the terms changed — written by
// Claude from the deal lines of all the prospect's mail. The saved one shows at once; only changed conversations are read
// again. Opening the tab may write the first one by itself under the daily limit.
export function DealBrief({ oid }) {
  const [d, setD] = useState(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState(null)
  const [ask, setAsk] = useState(0)
  useEffect(() => {
    let live = true
    const url = '/orgs/' + oid + '/deal'
    setErr(null)
    ;(async () => {
      try {
        const v = await api(url)
        if (!live) return
        setD(v)
        if (!v.can_ask || (!ask && v.limit)) return
        setBusy(true)
        const u = await post(url, ask ? { click: true } : { first: true })
        if (live) setD(u)
      } catch (e) { if (live) setErr(e.message) } finally { if (live) setBusy(false) }
    })()
    return () => { live = false }
  }, [oid, ask])
  if (!d) return err ? <div className="meta">{err}</div> : null
  const b = d.deal
  const names = b && nameList([...(d.names || []), ...owners(b.open_points)])
  return <div className="brief card" aria-label="Deal">
    <div className="meta"><b style={{ color: '#1A1631' }}>Deal</b> · {d.conversations} conversation{d.conversations === 1 ? '' : 's'}
      {b && ' · updated ' + fmtDate(Date.parse(d.updated_at), true)}
      {busy && <span role="status"> · {b ? `adding ${d.new} changed…` : 'reading the deal lines of their mail…'}</span>}</div>
    {b && <>
      <div><b>Stage:</b> <Rich text={b.stage} names={names} /></div>
      {b.next_step && <div className="me"><b>Next step:</b> <Rich text={b.next_step} names={names} /></div>}
      <List title="Deal structure" items={b.structure} names={names} pin={{ org: oid }} />
      <List title="Terms now" items={b.terms} names={names} pin={{ org: oid }} />
      <List title="Open points" items={b.open_points} names={names} />
      {b.history?.length > 0 && <div><b>Terms history</b><ol className="deal-hist">{b.history.map((x, i) => <li key={i}><Rich text={x} names={names} /></li>)}</ol></div>}
      {!b.structure?.length && !b.terms?.length && !b.history?.length && <div className="meta">The mail has no deal terms yet (no price, licences or contract).</div>}
    </>}
    {!d.conversations && <div className="empty">No conversations with this company yet.</div>}
    {d.can_ask && !busy && <div className="row">
      <button className="btn2 small" onClick={() => setAsk(ask + 1)}>{b ? `Add ${d.new} changed conversation${d.new === 1 ? '' : 's'}` : 'Write the deal history with Claude'}</button>
      <span className="meta">{d.limit ? "Today's Claude limit is reached (Claude usage): the deal waits for your click."
        : b ? '' : 'Reads the price, licence and contract lines of all their mail.'}</span></div>}
    {!b && !busy && d.ai_ready === false && <div className="meta">Add a Claude key for the deal history.</div>}
    {err && <div className="row"><span className="err">{err}</span><button className="lnk" onClick={() => setAsk(ask + 1)}>Try again</button></div>}
  </div>
}

// Prospects list (R207): fill the Deal tab of every prospect that has none or has changed mail, one at a time, on click.
export function DealsForAll() {
  const [list, setList] = useState(null); const [run, setRun] = useState(null); const [err, setErr] = useState(null)
  const load = () => api('/deals').then(setList).catch((e) => setErr(e.message))
  useEffect(() => { load() }, [])
  if (!list) return null
  const todo = list.filter((p) => p.conversations && p.new)
  const start = async () => {
    setErr(null)
    for (let i = 0; i < todo.length; i++) {
      setRun({ i: i + 1, n: todo.length, name: todo[i].name })
      try { await post('/orgs/' + todo[i].id + '/deal', { click: true }) } catch (e) { setErr(todo[i].name + ': ' + e.message) }
    }
    setRun(null); load()
  }
  const done = list.filter((p) => p.has_deal).length
  return <div className="row" aria-label="Deal history for all">
    {run ? <span className="meta" role="status">Deal history {run.i} / {run.n}: {run.name}…</span>
      : todo.length ? <><button className="btn2 small" onClick={start}>Deal history for {todo.length} prospect{todo.length === 1 ? '' : 's'}</button>
        <span className="meta">One Claude call each; {done} of {list.length} already have one.</span></>
        : <span className="meta">Deal history up to date for {done} prospect{done === 1 ? '' : 's'} (open one → Deal).</span>}
    {err && <span className="err">{err}</span>}
  </div>
}
