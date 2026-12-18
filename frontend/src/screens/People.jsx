import React, { useEffect, useMemo, useState } from 'react'
import Star from '../Star.jsx'
import { TopicTags } from '../TopicTag.jsx'
import { CardFields } from './Card.jsx'
import { List } from './CustomerBrief.jsx'
import { KeyFacts } from '../KeyFacts.jsx'
import { LinksBox } from '../Links.jsx'
import { Rich, OpenItems, nameList, owners } from '../Rich.jsx'
import { Phone, Address } from '../Contact.jsx'
import { api, patch, post, del, fmtDate, md } from '../lib.js'
import { useNav, useTitle } from '../nav.jsx'
import { go, Hint, Loading } from '../App.jsx'
import { TypeSelect } from './Crm.jsx'
import { CAT_LABEL } from '../labels.js'
import { C_IN, C_OUT, Compare, fmtN, Health, HBars, Heat, Kpi, MonthBars, Spark } from './charts.jsx'

const ago = (iso) => { const m = Math.round((Date.now() - Date.parse(iso)) / 60000); return m < 1 ? 'just now' : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} h ago` : `${Math.round(m / 1440)} d ago` }

// ---------------- People dashboard ----------------
export function PeopleStats({ q }) {
  const [period, setPeriod] = useNav('period', q.get('period') || '12m')
  const [tab, setTab] = useNav('tab', q.get('tab') || 'overview')
  const [d, setD] = useState(null); const [err, setErr] = useState(null); const [busy, setBusy] = useState(false)
  const load = (refresh) => { setBusy(true); setErr(null); return api(`/people/stats?period=${period}${refresh ? '&refresh=1' : ''}`).then(setD).catch(setErr).finally(() => setBusy(false)) }
  useEffect(() => { setD(null); load(false) }, [period])
  const thisYear = new Date().getFullYear()
  const periods = [['3m', '3 months'], ['12m', '12 months'], ['ytd', 'This year'], [String(thisYear - 1), String(thisYear - 1)], ['all', 'All time']]
  return <div className="stack">
    <div className="between"><h1 className="h1">People dashboard <Hint id="peoplestats">Who you talk to, how much and when, from your kept mail. Numbers are saved, so this opens instantly; <b>Refresh</b> recounts only the conversations that changed.</Hint></h1>
      {d && <CacheBar c={d.cache} busy={busy} onRefresh={() => load(true)} />}</div>
    <div className="row">
      <div className="pills" role="group" aria-label="Period">{periods.map(([k, l]) => <button key={k} className={'pill' + (period === k ? ' on' : '')} onClick={() => setPeriod(k)}>{l}</button>)}</div>
      <div className="pills" role="tablist" style={{ marginLeft: 'auto' }}>{[['overview', 'Charts'], ['scores', 'Scorecards'], ['reports', 'Reports']].map(([k, l]) =>
        <button key={k} role="tab" aria-selected={tab === k} className={'pill' + (tab === k ? ' on' : '')} onClick={() => setTab(k)}>{l}</button>)}</div>
    </div>
    {!d ? <Loading err={err} /> : <>
      {err && <div className="err">{String(err.message || err)}</div>}
      <Kpis k={d.kpis} />
      {tab === 'overview' && <Overview d={d} load={load} />}
      {tab === 'scores' && <Scorecards d={d} reload={() => load(true)} />}
      {tab === 'reports' && <Reports d={d} reload={() => load(true)} />}
    </>}
  </div>
}

function CacheBar({ c, busy, onRefresh }) {
  const why = c.pending ? `${c.pending} conversation${c.pending > 1 ? 's' : ''} changed` : c.edits_since ? 'people edited since' : c.day_changed ? 'from an earlier day' : ''
  const said = c.result === 'up_to_date' ? 'Already up to date' : c.result === 'recounted' ? `Recounted ${c.recounted + c.removed} conversation${c.recounted + c.removed === 1 ? '' : 's'}` : c.result === 'rebuilt' ? 'Rebuilt' : ''
  return <div className="row" style={{ gap: 8 }}>
    <span className={'meta' + (c.stale ? ' stalewarn' : '')} role="status">
      {c.from_cache ? 'Saved ' : 'Computed '}{ago(c.computed_at)}{c.stale && why ? ` · ${why}` : ''}{said && !c.stale ? ` · ${said}` : ''}</span>
    <button className={c.stale ? 'btn small' : 'btn2 small'} onClick={onRefresh} disabled={busy}>{busy ? 'Refreshing…' : 'Refresh'}</button>
  </div>
}

// The scan covers mail from `from` on; earlier months hold only older messages of conversations still going.
function ScanEarlier({ from, onDone }) {
  const [open, setOpen] = useState(false); const [st, setSt] = useState(null)   // st: {mode: wait|run|done|err, text}
  const f = new Date(from + 'T00:00:00')
  const opts = [3, 6, 12, 24].map((n) => { const x = new Date(f); x.setMonth(x.getMonth() - n); return [x.toISOString().slice(0, 10), n] })
  const [pick, setPick] = useState(opts[1][0])
  const fmt = (x) => new Date(x + 'T00:00:00').toLocaleDateString('en-US', { month: 'short', year: 'numeric' })
  const timer = React.useRef(null)
  const stop = () => { clearTimeout(timer.current); timer.current = null }
  useEffect(() => () => stop(), [])
  // follow the run: progress while it reads, then the result
  const follow = () => api('/sync').then((x) => {
    if (x.queued_from) {
      setSt({ mode: 'wait', text: 'Queued: starts by itself when the current update finishes. You can leave this page.' })
      timer.current = setTimeout(follow, 4000)
    } else if (x.running && x.trigger === 'earlier') {
      setSt({ mode: 'run', text: `${x.phase || 'Scanning earlier mail'}${x.read ? ` · ${x.read} conversations read` : ' · listing conversations…'}${x.note ? ' · Google asked to slow down, still going' : ''} · runs in the background, you can leave this page` })
      timer.current = setTimeout(follow, 3000)
    } else if (x.error) setSt({ mode: 'err', text: x.error })
    else { const r = x.last_result || {}; setSt({ mode: 'done', text: `Done: ${r.threads || 0} earlier conversations read${r.failed ? `, ${r.failed} could not be read. Scan again to retry them` : ''}.` }); onDone && onDone() }
  }).catch(() => { timer.current = setTimeout(follow, 5000) })
  useEffect(() => { api('/sync').then((x) => { if (x.queued_from || (x.running && x.trigger === 'earlier')) follow() }).catch(() => {}) }, [])
  const start = () => {
    setOpen(false); stop()
    post('/sync', { from: pick }).then(() => { window.dispatchEvent(new Event('om-sync')); setSt({ mode: 'run', text: 'Starting…' }); timer.current = setTimeout(follow, 1500) })
      .catch((e) => setSt({ mode: 'err', text: e.message }))
  }
  const busy = st && (st.mode === 'run' || st.mode === 'wait')
  return <div className="notice" style={{ marginTop: 10 }}>
    <span className="meta">Mail is scanned from <b>{fmt(from)}</b>. Earlier months show only older messages of conversations that are still going.</span>
    {busy ? null : !open ? <button className="btn" onClick={() => setOpen(true)}>
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true" style={{ marginRight: 6, verticalAlign: '-3px' }}><path d="M20 12a8 8 0 1 1-2.3-5.6M20 4v5h-5" /></svg>
      Scan earlier mail</button>
      : <span className="row" style={{ gap: 6 }}>
        <select value={pick} onChange={(e) => setPick(e.target.value)} aria-label="Scan back to">{opts.map(([v, n]) => <option key={v} value={v}>From {fmt(v)} ({n} more months)</option>)}</select>
        <button className="btn small" onClick={() => start()}>Start (read-only)</button><button className="btn2 small" onClick={() => setOpen(false)}>Cancel</button></span>}
    {st && <div className={'scanstat ' + st.mode} role="status" aria-live="polite">{busy && <span className="spin" aria-hidden="true" />}{st.text}</div>}
  </div>
}

function Kpis({ k }) {
  return <div className="kpis">
    <Kpi label="People you exchanged mail with" value={fmtN(k.people)} sub={`${k.external_people} external`} />
    <Kpi label="VIPs" value={k.vips} onClick={() => go('/people?vip=1')} />
    <Kpi label="Companies" value={k.orgs} />
    <Kpi label="Emails" value={fmtN(k.messages)} sub={`${fmtN(k.msgs_in)} in · ${fmtN(k.msgs_out)} out · ${fmtN(k.threads)} conversations`} />
    <Kpi label="Words in all emails" value={fmtN(k.words)} sub={`${fmtN(k.words_in)} theirs · ${fmtN(k.words_out)} mine`} />
    <Kpi label="Average words per email" value={k.avg_words} sub={`theirs ${k.avg_in} · mine ${k.avg_out}`} />
    <Kpi label="Mail with colleagues" value={k.internal_pct + '%'} sub="internal share" />
    <Kpi label="Strong / weak relationships" value={`${k.strong} / ${k.weak}`} sub="external people" />
  </div>
}

function Overview({ d, load }) {
  const g = d.groups
  return <div className="cols">
    <div className="wide stack">
      <div className="card"><p className="cap">Emails per month</p><MonthBars data={d.monthly} from={d.scanned_from} />
        {d.scanned_from && d.monthly.some((m) => m.month < d.scanned_from.slice(0, 7)) && <ScanEarlier from={d.scanned_from} onDone={() => load(true)} />}</div>
      <div className="card"><p className="cap">Where most interaction is — companies</p>
        <HBars rows={d.by_org.map((o) => ({ label: o.name, sub: `${o.people} ${o.people === 1 ? 'person' : 'people'}${o.vips ? ` · ${o.vips} VIP` : ''}`,
          a: o.msgs_in, b: o.msgs_out, total: o.msgs, onClick: o.id ? () => go('/org/' + o.id) : null }))} /></div>
      <div className="card"><p className="cap">Top people (external)</p>
        <HBars rows={d.top_people.map((p) => ({ label: p.name + (p.vip ? ' ★' : ''), sub: p.org || '', a: p.msgs_in, b: p.msgs_out, total: p.msgs, onClick: () => go('/person/' + p.id) }))} /></div>
      <div className="card"><p className="cap">When</p><Heat heat={d.heat} /></div>
    </div>
    <div className="narrow stack">
      <div className="card"><p className="cap">VIP vs not VIP</p><Compare groups={g.vip} /></div>
      <div className="card"><p className="cap">Internal vs external</p><Compare groups={g.scope} /></div>
      <div className="card"><p className="cap">By relationship type</p><p className="meta">Emails per type; the number after the name is people.</p>
        <HBars split={false} rows={g.category.map((c) => ({ label: CAT_LABEL[c.key] || c.key, sub: String(c.people), total: c.msgs,
          onClick: () => go('/people?category=' + c.key) }))} /></div>
      <div className="card"><p className="cap">How long emails are</p>
        <HBars split={false} unit="words" rows={[{ label: 'Theirs', total: d.kpis.avg_in, color: C_IN }, { label: 'Mine', total: d.kpis.avg_out, color: C_OUT },
          { label: 'All', total: d.kpis.avg_words }]} />
        <p className="meta">Average words per email. Counts the message text, including quoted history where the sender kept it.</p></div>
    </div>
  </div>
}

const COLS = [['name', 'Person'], ['score', 'Score'], ['msgs', 'Emails'], ['msgs_in', 'From them'], ['msgs_out', 'From me'],
  ['avg_in', 'Avg words theirs'], ['avg_out', 'Avg words mine'], ['threads', 'Conversations'], ['days_since', 'Days since'], ['trend', '3-month trend']]

function Scorecards({ d }) {
  const [view, setView] = useNav('view', 'people'); const [sort, setSort] = useNav('sort', ['msgs', -1]); const [f, setF] = useNav('f', { cat: '', scope: 'external', vip: false, q: '' })
  const rows = useMemo(() => {
    let r = d.scorecards.filter((c) => (!f.cat || c.category === f.cat) && (!f.vip || c.vip) && (f.scope === 'all' || c.internal === (f.scope === 'internal'))
      && (!f.q || (c.name + ' ' + (c.org || '') + ' ' + c.email).toLowerCase().includes(f.q.toLowerCase())))
    const [k, dir] = sort
    const val = (c) => (k === 'trend' ? c.recent_3m - c.prev_3m : k === 'name' ? c.name.toLowerCase() : c[k] ?? 1e9)
    return [...r].sort((a, b) => (val(a) > val(b) ? dir : val(a) < val(b) ? -dir : 0))
  }, [d, sort, f])
  const cats = [...new Set(d.scorecards.map((c) => c.category))]
  const th = (k, l) => <th key={k}><button className="sortbtn" onClick={() => setSort([k, sort[0] === k ? -sort[1] : k === 'name' ? 1 : -1])}>{l}{sort[0] === k ? (sort[1] > 0 ? ' ↑' : ' ↓') : ''}</button></th>
  return <div className="stack">
    <div className="row">
      <div className="pills">{[['people', 'People'], ['orgs', 'Companies']].map(([k, l]) => <button key={k} className={'pill' + (view === k ? ' on' : '')} onClick={() => setView(k)}>{l}</button>)}</div>
      {view === 'people' && <>
        <input className="inp" style={{ width: 200 }} placeholder="Filter" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} aria-label="Filter scorecards" />
        <select className="sel" value={f.scope} onChange={(e) => setF({ ...f, scope: e.target.value })} aria-label="Internal or external"><option value="external">External</option><option value="internal">Internal</option><option value="all">Everyone</option></select>
        <select className="sel" value={f.cat} onChange={(e) => setF({ ...f, cat: e.target.value })} aria-label="Type"><option value="">All types</option>{cats.map((c) => <option key={c} value={c}>{CAT_LABEL[c] || c}</option>)}</select>
        <button className={'pill' + (f.vip ? ' on' : '')} onClick={() => setF({ ...f, vip: !f.vip })}>VIP only</button></>}
      <a className="btn2 small" style={{ marginLeft: 'auto', textDecoration: 'none', display: 'inline-flex', alignItems: 'center' }} href={`/api/people/stats.csv?period=${d.period}`} download>Export CSV</a>
    </div>
    <p className="meta">Score 0–100 = how recent (40) + how much mail (30) + how two-way it is (30). Strong 70+, weak under 40.</p>
    {view === 'people' ? <div className="tblwrap"><table className="tbl"><thead><tr>{COLS.map(([k, l]) => th(k, l))}</tr></thead><tbody>
      {rows.slice(0, 200).map((c) => <tr key={c.id}>
        <td><button className="subj" style={{ fontSize: 14 }} onClick={() => go('/person/' + c.id)}>{c.name}</button>{c.vip && <span className="tag warn" style={{ marginLeft: 6 }}>VIP</span>}
          <div className="meta">{c.org || 'No company'} · {CAT_LABEL[c.category] || c.category}</div></td>
        <td><Health h={c.health} score={c.score} /></td><td>{c.msgs}</td><td>{c.msgs_in}</td><td>{c.msgs_out}</td><td>{c.avg_in}</td><td>{c.avg_out}</td>
        <td>{c.threads}</td><td>{c.days_since ?? '—'}</td>
        <td className="meta">{c.recent_3m} vs {c.prev_3m} {c.recent_3m > c.prev_3m ? '▲' : c.recent_3m < c.prev_3m ? '▼' : ''}</td></tr>)}
    </tbody></table>{rows.length > 200 && <div className="meta" style={{ padding: 8 }}>Showing 200 of {rows.length}. Export CSV for all.</div>}
      {!rows.length && <div className="empty" style={{ padding: 10 }}>No one matches</div>}</div>
      : <div className="tblwrap"><table className="tbl"><thead><tr><th>Company</th><th>Type</th><th>Best score</th><th>Emails</th><th>From them</th><th>From me</th><th>People</th><th>VIPs</th><th>Words</th><th>Last contact</th></tr></thead><tbody>
        {d.org_scorecards.map((o, i) => <tr key={o.id || 'none' + i}><td>{o.id ? <button className="subj" style={{ fontSize: 14 }} onClick={() => go('/org/' + o.id)}>{o.name}</button> : o.name}</td>
          <td>{o.kind || '—'}</td><td><Health h={o.health} score={o.score} /></td><td>{o.msgs}</td><td>{o.msgs_in}</td><td>{o.msgs_out}</td><td>{o.people}</td><td>{o.vips}</td><td>{fmtN(o.words)}</td><td>{fmtDate(o.last_ms)}</td></tr>)}
      </tbody></table></div>}
  </div>
}

function Reports({ d, reload }) {
  const r = d.reports
  const vip = (id) => patch('/people/' + id, { importance: 'vip' }).then(reload)
  const list = (items, line, action) => items.length ? items.map((c) => <div key={c.id} className="item">
    <span><button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/person/' + c.id)}>{c.name}</button>{c.vip && <span className="tag warn" style={{ marginLeft: 6 }}>VIP</span>}
      <br /><span className="meta">{c.org || 'No company'} · {line(c)}</span></span>{action && action(c)}</div>) : <div className="empty">Nothing here — good.</div>
  return <div className="cols">
    <div className="wide stack">
      <div className="card"><p className="cap">Going cold</p><p className="meta">VIPs and regular contacts with no mail for 30+ days.</p>
        {list(r.going_cold, (c) => `last mail ${c.days_since} days ago · ${c.msgs} emails in the period`)}</div>
      <div className="card"><p className="cap">They write, I hardly answer</p><p className="meta">External people who sent 5+ emails while I sent under a fifth as many.</p>
        {list(r.one_sided, (c) => `${c.msgs_in} from them · ${c.msgs_out} from me`)}</div>
      <div className="card"><p className="cap">Rising</p><p className="meta">Last 3 months at least 50% above the 3 before.</p>
        {list(r.rising, (c) => `${c.recent_3m} emails in the last 3 months vs ${c.prev_3m} before`)}</div>
    </div>
    <div className="narrow stack">
      <div className="card"><p className="cap">Make VIP?</p><p className="meta">Your busiest external contacts not marked VIP.</p>
        {list(r.suggest_vip, (c) => `${c.msgs} emails · score ${c.score}`, (c) => <button className="btn2 small" onClick={() => vip(c.id)}>Mark VIP</button>)}</div>
      <div className="card"><p className="cap">Companies without a type</p><p className="meta">Set customer, supplier… so the charts and Review rank them right.</p>
        {r.unsorted_orgs.length ? r.unsorted_orgs.map((o) => <div key={o.id} className="item"><span><button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/org/' + o.id)}>{o.name}</button><br /><span className="meta">{o.msgs} emails · {o.people} people</span></span>
          <TypeSelect value="" placeholder="Set type…" label={'Type of ' + o.name} onPick={(k) => patch('/orgs/' + o.id, { kind: k }).then(reload)} /></div>)
          : <div className="empty">All typed.</div>}</div>
    </div>
  </div>
}

// ---------------- One person: tabs (R180) ----------------
// Overview = how to reach them (from their signature + what you typed) and, for outside people, the "what to know"
// summary; then Card, Web profile, Conversations, Activity, Edit.
export function Person({ param, q }) {
  const [p, setP] = useState(null); const [err, setErr] = useState(null); const [opts, setOpts] = useState(null); const [msg, setMsg] = useState('')
  const [tab, setTab] = useNav('tab', q?.get?.('tab') || 'overview')
  const load = () => api('/people/' + param).then(setP).catch(setErr)
  useEffect(() => { load(); api('/crm/options').then(setOpts).catch(() => {}) }, [param])
  useTitle(p?.name)
  if (!p) return <Loading err={err} />
  const run = (pr, ok) => { setMsg(''); return pr.then((x) => { setP(x); if (ok) setMsg(ok) }).catch((x) => setMsg('! ' + x.message)) }
  const save = (body) => run(patch('/people/' + p.id, body))
  const field = (f, label, ph) => <div><label className="lbl" htmlFor={'f-' + f}>{label}</label>
    <input id={'f-' + f} className="inp" key={p.id + f + (p[f] || '')} defaultValue={p[f] || ''} placeholder={ph}
      onBlur={(e) => e.target.value !== (p[f] || '') && save({ [f]: e.target.value })} /></div>
  const s = p.stats
  const tabs = [['overview', 'Overview'], ['card', 'Card'], ...(p.internal ? [] : [['web', 'Web profile']]),
    ['conversations', 'Conversations', s.conversations.length], ['activity', 'Activity'], ['edit', 'Edit']]
  const cur = tabs.some(([k]) => k === tab) ? tab : 'overview'
  return <div className="stack">
    <div className="between"><div><h1 className="h1">{p.name} {p.importance === 'vip' && <span className="tag warn">VIP</span>} <Hint id="person-tabs">Everything about {p.name.split(' ')[0]} in tabs. Phone, role and website come from their email signature by themselves; what you type in Edit wins. Nothing here changes Gmail.</Hint></h1>
      <div className="meta">{p.role ? p.role + ' · ' : ''}{p.org ? <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/org/' + p.org_id)}>{p.org}</button> : 'No company'} · {CAT_LABEL[p.category] || p.category} · {p.internal ? 'Internal' : 'External'}</div></div>
      <div className="row"><label className="sr" htmlFor="pstatus">Status</label>
        <select id="pstatus" className="sel" value={p.active === 0 ? '0' : '1'} onChange={(e) => save({ active: e.target.value === '1' })}><option value="1">Active</option><option value="0">Not active</option></select>
        <label className="sr" htmlFor="imp">Importance</label>
        <select id="imp" className="sel" value={p.importance} onChange={(e) => save({ importance: e.target.value })}><option value="vip">VIP</option><option value="normal">Normal</option><option value="low">Low</option></select></div></div>
    <div className="tabbar" role="tablist" aria-label="Person">{tabs.map(([k, l, n]) =>
      <button key={k} type="button" role="tab" aria-selected={cur === k} className={cur === k ? 'on' : ''} onClick={() => setTab(k)}>{l}{n != null && <span className="n">{n}</span>}</button>)}</div>
    {msg && <div className={msg.startsWith('!') ? 'err' : 'ok'}>{msg.replace(/^! /, '')}</div>}

    {cur === 'overview' && <div className="cols">
      <div className="wide stack">
        {!p.internal && <PersonBrief pid={p.id} />}
        {(p.notes || p.instructions) && <div className="card stack"><div className="between"><p className="cap">Card</p><button className="lnk" onClick={() => setTab('card')}>Edit</button></div>
          {p.notes && <div><b>About:</b> {p.notes}</div>}{p.instructions && <div><b>How to work with them:</b> {p.instructions}</div>}</div>}
      </div>
      <div className="narrow stack"><Contact p={p} onEdit={() => setTab('edit')} />
        <KeyFacts person={p.id} name={p.name.split(' ')[0]} />
        <LinksBox key={'lk' + p.id} owner={{ person: p.id }} name={p.name.split(' ')[0]} />
        <div className="card"><p className="cap">With you</p>
          <div className="kpis two"><Kpi label="From them" value={s.msgs_in} /><Kpi label="From me" value={s.msgs_out} /></div>
          <div className="meta" style={{ marginTop: 8 }}>First mail {fmtDate(s.first_ms)} · last {fmtDate(s.last_ms)}</div><Spark data={s.monthly} /></div></div>
    </div>}

    {cur === 'card' && <div className="card stack"><p className="cap">Card</p>
      <div className="meta">What you know about {p.name.split(' ')[0]} and how to work with them. The AI follows it when it writes a reply to them.</div>
      <CardFields id={'p' + p.id} item={p} onSave={save} rows={5} /></div>}

    {cur === 'web' && <Profile p={p} run={run} />}

    {cur === 'conversations' && <div className="card">{s.conversations.length ? s.conversations.map((t) => <div key={t.gmail_thread_id} className="item">
      <button className="lnk" style={{ padding: 0, minHeight: 0, textAlign: 'left' }} onClick={() => go('/thread/' + t.gmail_thread_id)}><Star id={t.gmail_thread_id} />{t.subject || '(no subject)'}</button>
      <span className="wt-side"><TopicTags id={t.gmail_thread_id} /><span className="meta" style={{ whiteSpace: 'nowrap' }}>{fmtDate(t.latest_ms)} · {t.message_count}</span></span></div>) : <div className="empty">None kept</div>}</div>}

    {cur === 'activity' && <div className="cols">
      <div className="wide card"><div className="between"><p className="cap">Emails per month</p><span className="meta">all time</span></div><MonthBars data={s.monthly} height={160} /></div>
      <div className="narrow card"><p className="cap">Scorecard</p>
        <div className="kpis two"><Kpi label="From them" value={s.msgs_in} sub={`avg ${s.avg_in} words`} /><Kpi label="From me" value={s.msgs_out} sub={`avg ${s.avg_out} words`} />
          <Kpi label="Conversations" value={s.threads || 0} /><Kpi label="Words total" value={fmtN(s.words_in + s.words_out)} /></div>
        <div className="meta" style={{ marginTop: 8 }}>First mail {fmtDate(s.first_ms)} · last {fmtDate(s.last_ms)}</div><Spark data={s.monthly} /></div>
    </div>}

    {cur === 'edit' && <div className="cols">
      <div className="wide stack">
        <div className="meta">{p.vip_set === 'user' ? <>Importance set by you. <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => save({ importance: 'auto' })}>Let the VIP rules decide</button></>
          : p.vip_reason ? <>VIP by rule: {p.vip_reason}. </> : <>No VIP rule matches. </>}
          {p.vip_set !== 'user' && <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/playbook?tab=vip')}>VIP rules</button>}</div>
        <div className="card stack"><p className="cap">Details</p>
          <div className="formgrid">
            {field('name', 'Name')}
            <div><label className="lbl" htmlFor="f-org">Company</label>
              <input id="f-org" className="inp" list="orglist" key={'org' + p.org_id} defaultValue={p.org || ''} placeholder="Pick or type a new company"
                onBlur={(e) => e.target.value !== (p.org || '') && save({ org_name: e.target.value })} />
              <datalist id="orglist">{opts?.orgs.map((o) => <option key={o.id} value={o.name} />)}</datalist></div>
            <div><label className="lbl" htmlFor="f-cat">Type</label>
              <select id="f-cat" className="sel" style={{ width: '100%' }} value={p.category_set || ''} onChange={(e) => save({ category: e.target.value })}>
                <option value="">{p.category_set ? 'Auto (from the company)' : `Auto — ${CAT_LABEL[p.category] || p.category} (from the company)`}</option>
                {(opts?.categories || []).map((c) => <option key={c} value={c}>{CAT_LABEL[c]}</option>)}</select></div>
            {field('role', 'Role / title', p.role_src === 'sig' ? 'from their signature' : 'e.g. QA Director')}
            {field('relationship', 'Relationship', 'e.g. decision maker, reports to me, friend')}
            {field('phone', 'Phone')}
            <div><label className="lbl" htmlFor="f-li">LinkedIn</label>
              <input id="f-li" className="inp" key={'li' + (p.linkedin_url || '')} defaultValue={p.linkedin_url || ''} placeholder="linkedin.com/in/…"
                onBlur={(e) => e.target.value !== (p.linkedin_url || '') && save({ linkedin_url: e.target.value })} />
              <div className="meta">{p.linkedin_url && <><a href={p.linkedin_url} target="_blank" rel="noreferrer">Open profile</a> · </>}
                {p.linkedin_src === 'mail' ? 'found in their signature · ' : p.linkedin_src === 'web' ? 'found by the profile · ' : ''}
                <a href={p.linkedin_search} target="_blank" rel="noreferrer">Find on LinkedIn</a></div></div>
          </div>
          {(p.role_src === 'sig' || p.phone_src === 'sig') && <div className="meta">Role and phone marked from the signature follow their newest signature. Type your own and it stays; clear it and the signature fills it again.</div>}
        </div>
      </div>
      <div className="narrow stack"><Emails p={p} run={run} /><Merge p={p} run={run} /></div>
    </div>}
  </div>
}

const PHONE_KIND = { mobile: 'Mobile', office: 'Office', phone: 'Phone' }

// How to reach them: what you typed + what their signature says (R180).
function Contact({ p, onEdit }) {
  const sig = p.signature
  const fromSig = (src) => src === 'sig' ? <span className="meta"> · signature</span> : null
  const phones = [...(p.phone ? [{ number: p.phone, kind: p.phone_src === 'sig' ? (sig?.phones.find((x) => x.number === p.phone)?.kind || 'phone') : 'phone', mine: true }] : []),
    ...(sig?.phones || []).filter((x) => x.number !== p.phone)]
  const row = (label, v) => v ? <div className="contact-row"><span className="meta">{label}</span><span>{v}</span></div> : null
  return <div className="card stack contact-card" aria-label="Contact details"><div className="between"><p className="cap">Contact</p><button className="lnk" onClick={onEdit}>Edit</button></div>
    {row('Role', p.role && <>{p.role}{fromSig(p.role_src)}</>)}
    {row('Company', p.org ? <button className="lnk tight" onClick={() => go('/org/' + p.org_id)}>{p.org}</button> : sig?.company)}
    {row('Email', <>{p.emails.map((e) => <div key={e.email}><a href={'mailto:' + e.email} style={{ wordBreak: 'break-all' }}>{e.email}</a></div>)}
      {(sig?.emails || []).filter((e) => !p.emails.some((x) => x.email === e)).map((e) => <div key={e} className="meta" style={{ wordBreak: 'break-all' }}>{e} (in signature)</div>)}</>)}
    {phones.map((x, i) => <React.Fragment key={x.number}>{row(i === 0 || PHONE_KIND[x.kind] !== PHONE_KIND[phones[i - 1].kind] ? PHONE_KIND[x.kind] || 'Phone' : '',
      <><Phone number={x.number} />{x.mine ? fromSig(p.phone_src) : <span className="meta"> · signature</span>}</>)}</React.Fragment>)}
    {row('Website', sig?.website && <a href={sig.website} target="_blank" rel="noreferrer">{sig.website.replace(/^https?:\/\//, '')}</a>)}
    {row('Address', sig?.address && <Address text={sig.address} />)}
    {row('LinkedIn', p.linkedin_url && <a href={p.linkedin_url} target="_blank" rel="noreferrer">Profile</a>)}
    {sig?.sig_text ? <details><summary className="meta">Their signature{sig.found_ms ? ', ' + fmtDate(sig.found_ms) : ''}</summary><pre className="sig-text">{sig.sig_text}</pre></details>
      : !p.internal && <div className="meta">No signature found in their mail yet.</div>}
  </div>
}



// What to know about an outside person: Claude, from a year of your mail with them (R180). Like the customer summary:
// the first one is written when you open the person (under the daily limit), later only changed conversations are read.
function PersonBrief({ pid }) {
  const [d, setD] = useState(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState(null); const [ask, setAsk] = useState(0)
  useEffect(() => {
    let live = true
    const url = '/people/' + pid + '/brief'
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
  }, [pid, ask])
  if (!d) return err ? <div className="meta">{err}</div> : null
  const b = d.brief
  if (!d.conversations && !b) return <div className="card"><p className="cap">What to know</p><div className="meta">No kept conversations with them in the last year.</div></div>
  const names = b && nameList([d.name, ...owners(b.open_items)])
  return <div className="card brief" aria-label="What to know">
    <div className="meta"><b style={{ color: '#1A1631' }}>What to know</b> · {d.conversations} conversation{d.conversations === 1 ? '' : 's'} this year
      {b && ' · updated ' + fmtDate(Date.parse(d.updated_at), true)}
      {busy && <span role="status"> · {b ? `adding ${d.new} changed…` : 'reading your mail with them…'}</span>}</div>
    {b && <>
      <div><Rich text={b.who} names={names} /></div>
      {b.for_me && <div className="me"><b>For you:</b> <Rich text={b.for_me} names={names} /></div>}
      <List title="Things to know" items={b.to_know} names={names} pin={{ person: pid }} />
      <OpenItems key={pid} items={b.open_items} scope={'person-' + pid} names={names} />
      <List title="Recent" items={b.recent} names={names} />
      {b.topics?.length > 0 && <div className="row" style={{ gap: 6 }}><b>Writes about:</b>{b.topics.map((t) => <span key={t} className="tag">{t}</span>)}</div>}
    </>}
    {d.can_ask && !busy && <div className="row">
      <button className="btn2 small" onClick={() => setAsk(ask + 1)}>{b ? `Add ${d.new} changed conversation${d.new === 1 ? '' : 's'}` : 'Summarize with Claude'}</button>
      <span className="meta">{d.limit ? "Today's Claude limit is reached (Claude usage): the summary waits for your click." : ''}</span></div>}
    {!b && !busy && d.ai_ready === false && <div className="meta">Add a Claude key for a summary of this person.</div>}
    {err && <div className="row"><span className="err">{err}</span><button className="lnk" onClick={() => setAsk(ask + 1)}>Try again</button></div>}
  </div>
}

function Profile({ p, run }) {
  const [busy, setBusy] = useState(false)
  const pr = p.profile
  const write = () => { setBusy(true); run(post(`/people/${p.id}/profile`, {}), 'Profile written').finally(() => setBusy(false)) }
  return <div className="card stack"><div className="between"><p className="cap">Profile</p>
    <button className={pr ? 'btn2 small' : 'btn small'} onClick={write} disabled={busy || !p.ai_ready} title={p.ai_ready ? '' : 'Needs a Claude API key'}>
      {busy ? 'Searching the web…' : pr ? 'Refresh' : 'Write profile'}</button></div>
    {pr ? <><div className="md" dangerouslySetInnerHTML={{ __html: md(pr.result_md) }} />
      <div className="meta">Written {fmtDate(Date.parse(pr.created_at))} · {pr.web_searches} web searches · check the links before you rely on them</div></>
      : <div className="meta">Who they are, background, company and talking points, from public web pages (LinkedIn as search shows it) and your mail with them. Uses Claude with web search; the cost shows in Usage.{!p.ai_ready && ' Needs a Claude API key.'}</div>}
  </div>
}

// Profiles for many people at once: VIPs and / or leads without a recent profile, one after the other (Stop any time).
export function BatchProfiles({ onClose }) {
  const [scope, setScope] = useState('both'); const [c, setC] = useState(null); const [st, setSt] = useState(null)
  const stop = React.useRef(false)
  useEffect(() => { setC(null); api('/profiles/candidates?scope=' + scope).then(setC).catch((e) => setSt({ err: e })) }, [scope])
  useEffect(() => () => { stop.current = true }, [])   // leaving the page stops the run
  const cost = (n) => (n * c.avg_usd).toFixed(2)
  const start = async () => {
    const todo = c.people.filter((x) => !x.fresh); stop.current = false
    let done = 0; const failed = []
    for (const x of todo) {
      if (stop.current) break
      setSt({ text: `Writing ${done + failed.length + 1} of ${todo.length}: ${x.name}…`, run: true })
      try { await post(`/people/${x.id}/profile`, {}); done++ } catch (e) { failed.push(x.name); if (/API key/.test(e.message)) break }
    }
    setSt({ text: `Done: ${done} profile${done === 1 ? '' : 's'} written${failed.length ? `; failed: ${failed.join(', ')}` : ''}${stop.current ? ' (stopped)' : ''}.` })
    api('/profiles/candidates?scope=' + scope).then(setC)
  }
  return <div className="card stack"><div className="between"><p className="cap">Profiles for VIPs and leads</p><button className="lnk" onClick={onClose}>Close</button></div>
    <div className="pills" role="group" aria-label="Who">{[['both', 'VIPs + leads'], ['vip', 'VIPs'], ['leads', 'Leads']].map(([k, l]) =>
      <button key={k} className={'pill' + (scope === k ? ' on' : '')} onClick={() => setScope(k)} disabled={st?.run}>{l}</button>)}</div>
    {!c ? <Loading err={st?.err} /> : <>
      <div className="meta">{c.people.length} external {c.people.length === 1 ? 'person' : 'people'}; <b>{c.todo}</b> without a profile from the last 90 days.
        {c.avg_usd ? `About $${cost(c.todo)} in all, from what your profiles have cost so far.` : 'Write one profile on a person page first: then the cost of the rest is known.'} Keep this page open while it runs. Leads = people at prospect / lead companies or typed Prospect.</div>
      <div className="row">{st?.run ? <button className="btn2 small" onClick={() => { stop.current = true }}>Stop</button>
        : <button className="btn small" disabled={!c.todo || !c.ai_ready || !c.avg_usd} onClick={() => confirm(`Write ${c.todo} profiles (about $${cost(c.todo)})?`) && start()}>Write {c.todo} profiles</button>}
        {!c.ai_ready && <span className="meta">Needs a Claude API key.</span>}</div></>}
    {st?.text && <div className={'scanstat ' + (st.run ? 'run' : 'done')} role="status" aria-live="polite">{st.run && <span className="spin" aria-hidden="true" />}{st.text}</div>}
  </div>
}

function Emails({ p, run }) {
  const [e, setE] = useState('')
  return <div className="card"><p className="cap">Email addresses</p>
    {p.emails.map((x) => <div key={x.email} className="item"><span style={{ wordBreak: 'break-all' }}>{x.email}</span>
      {p.emails.length > 1 && <button className="lnk danger" title="Make this address a separate person (its mail goes with it)"
        onClick={() => confirm(`Split ${x.email} out into its own person?`) && run(del(`/people/${p.id}/emails/${encodeURIComponent(x.email)}`), `${x.email} is now a separate person`)}>Split out</button>}</div>)}
    <form className="row" style={{ marginTop: 8 }} onSubmit={(ev) => { ev.preventDefault(); e.trim() && run(post(`/people/${p.id}/emails`, { email: e.trim() }), 'Email added').then(() => setE('')) }}>
      <input className="inp" style={{ flex: 1 }} type="email" placeholder="Add another address" value={e} onChange={(ev) => setE(ev.target.value)} aria-label="Add email address" />
      <button className="btn2 small">Add</button></form></div>
}

function Merge({ p, run }) {
  const [q, setQ] = useState(''); const [hits, setHits] = useState([])
  useEffect(() => { if (q.length < 2) { setHits([]); return } const t = setTimeout(() => api('/people?limit=8&q=' + encodeURIComponent(q)).then((r) => setHits(r.filter((x) => x.id !== p.id))), 200); return () => clearTimeout(t) }, [q])
  const merge = (o) => confirm(`Merge ${o.name} (${o.email}) into ${p.name}? Their emails and mail move here.`) &&
    run(post(`/people/${o.id}/merge`, { into: p.id }), `${o.name} merged in`).then(() => setQ(''))
  return <div className="card"><p className="cap">Same person?</p>
    {p.maybe_same.length > 0 && <div style={{ marginBottom: 6 }}>{p.maybe_same.map((o) => <div key={o.id} className="item"><span>{o.name}<br /><span className="meta">{o.email}</span></span>
      <button className="btn2 small" onClick={() => merge(o)}>Merge here</button></div>)}</div>}
    <input className="inp" placeholder="Find someone to merge into this person" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Find a person to merge" />
    {hits.map((o) => <div key={o.id} className="item"><span>{o.name}<br /><span className="meta">{o.email}{o.org ? ' · ' + o.org : ''}</span></span>
      <button className="btn2 small" onClick={() => merge(o)}>Merge here</button></div>)}</div>
}
