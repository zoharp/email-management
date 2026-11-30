import React, { useEffect, useMemo, useState } from 'react'
import Star from '../Star.jsx'
import { CardFields } from './Card.jsx'
import { api, patch, post, del, fmtDate, md } from '../lib.js'
import { useNav, useTitle } from '../nav.jsx'
import { go, Hint, Loading } from '../App.jsx'
import { TypeSelect } from './Crm.jsx'
import { C_IN, C_OUT, Compare, fmtN, Health, HBars, Heat, Kpi, MonthBars, Spark } from './charts.jsx'

export const CAT_LABEL = { customer: 'Customer', prospect: 'Prospect', partner: 'Partner', contractor: 'Contractor', supplier: 'Supplier',
  colleague: 'Colleague', investor: 'Investor', advisor: 'Advisor', personal: 'Personal', other: 'Other', unsorted: 'Unsorted' }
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
    <div className="between"><h1 className="h1">People dashboard</h1>
      {d && <CacheBar c={d.cache} busy={busy} onRefresh={() => load(true)} />}</div>
    <Hint id="peoplestats">Who you talk to, how much and when, from your kept mail. Numbers are saved, so this opens instantly; <b>Refresh</b> recounts only the conversations that changed.</Hint>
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

// ---------------- One person: edit everything ----------------
export function Person({ param }) {
  const [p, setP] = useState(null); const [err, setErr] = useState(null); const [opts, setOpts] = useState(null); const [msg, setMsg] = useState('')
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
  return <div className="stack">
    <div className="between"><div><h1 className="h1">{p.name} {p.importance === 'vip' && <span className="tag warn">VIP</span>}</h1>
      <div className="meta">{p.org ? <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/org/' + p.org_id)}>{p.org}</button> : 'No company'} · {CAT_LABEL[p.category] || p.category} · {p.internal ? 'Internal' : 'External'}</div></div>
      <div className="row"><label className="sr" htmlFor="imp">Importance</label>
        <select id="imp" className="sel" value={p.importance} onChange={(e) => save({ importance: e.target.value })}><option value="vip">VIP</option><option value="normal">Normal</option><option value="low">Low</option></select></div></div>
    <div className="meta">{p.vip_set === 'user' ? <>Importance set by you. <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => save({ importance: 'auto' })}>Let the VIP rules decide</button></>
      : p.vip_reason ? <>VIP by rule: {p.vip_reason}. </> : <>No VIP rule matches. </>}
      {p.vip_set !== 'user' && <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/playbook?tab=vip')}>VIP rules</button>}</div>
    <Hint id="person">Change anything here: name, company, type, VIP, emails, LinkedIn. <b>Write profile</b> sums them up from the web. Changes show in Review, Insights and the dashboard. Nothing here changes Gmail.</Hint>
    {msg && <div className={msg.startsWith('!') ? 'err' : 'ok'}>{msg.replace(/^! /, '')}</div>}
    <div className="cols">
      <div className="wide stack">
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
            {field('role', 'Role / title', 'e.g. QA Director')}
            {field('relationship', 'Relationship', 'e.g. decision maker, reports to me, friend')}
            {field('phone', 'Phone')}
            <div><label className="lbl" htmlFor="f-li">LinkedIn</label>
              <input id="f-li" className="inp" key={'li' + (p.linkedin_url || '')} defaultValue={p.linkedin_url || ''} placeholder="linkedin.com/in/…"
                onBlur={(e) => e.target.value !== (p.linkedin_url || '') && save({ linkedin_url: e.target.value })} />
              <div className="meta">{p.linkedin_url && <><a href={p.linkedin_url} target="_blank" rel="noreferrer">Open profile</a> · </>}
                {p.linkedin_src === 'mail' ? 'found in their signature · ' : p.linkedin_src === 'web' ? 'found by the profile · ' : ''}
                <a href={p.linkedin_search} target="_blank" rel="noreferrer">Find on LinkedIn</a></div></div>
          </div>
        </div>
        <div className="card stack"><p className="cap">Card</p>
          <div className="meta">What you know about {p.name.split(' ')[0]} and how to work with them. The AI follows it when it writes a reply to them.</div>
          <CardFields id={'p' + p.id} item={p} onSave={save} /></div>
        {!p.internal && <Profile p={p} run={run} />}
        <div className="card"><div className="between"><p className="cap">Emails per month</p><span className="meta">all time</span></div><MonthBars data={s.monthly} height={120} /></div>
        <div className="card"><p className="cap">Conversations</p>{s.conversations.length ? s.conversations.map((t) => <div key={t.gmail_thread_id} className="item">
          <button className="lnk" style={{ padding: 0, minHeight: 0, textAlign: 'left' }} onClick={() => go('/thread/' + t.gmail_thread_id)}><Star id={t.gmail_thread_id} />{t.subject || '(no subject)'}</button>
          <span className="meta" style={{ whiteSpace: 'nowrap' }}>{fmtDate(t.latest_ms)} · {t.message_count}</span></div>) : <div className="empty">None kept</div>}</div>
      </div>
      <div className="narrow stack">
        <div className="card"><p className="cap">Scorecard</p>
          <div className="kpis two"><Kpi label="From them" value={s.msgs_in} sub={`avg ${s.avg_in} words`} /><Kpi label="From me" value={s.msgs_out} sub={`avg ${s.avg_out} words`} />
            <Kpi label="Conversations" value={s.threads || 0} /><Kpi label="Words total" value={fmtN(s.words_in + s.words_out)} /></div>
          <div className="meta" style={{ marginTop: 8 }}>First mail {fmtDate(s.first_ms)} · last {fmtDate(s.last_ms)}</div><Spark data={s.monthly} /></div>
        <Emails p={p} run={run} />
        <Merge p={p} run={run} />
      </div>
    </div>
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
