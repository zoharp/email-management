import React, { useEffect, useMemo, useState } from 'react'
import { api, post } from '../lib.js'
import { useNav } from '../nav.jsx'
import { Hint, Loading } from '../App.jsx'
import { Kpi, Legend, HBars, fmtN } from './charts.jsx'

// Claude usage and cost (D49): what the AI features cost, where the money goes, every call.
// Colours: categorical slots 1-8 in fixed order per feature (9th+ = grey, named in legend + tables) (validated, worst adjacent CVD ΔE 11.8); identity is
// never colour alone — every chart has a legend and the tables below repeat the numbers.
const ORDER = ['summaries', 'topic_brief', 'wizard', 'draft', 'knowledge', 'reply_style', 'orgsort', 'assistant']
const SLOTS = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647']
const OTHER = '#8a8796'
export const colorOf = (s) => (ORDER.indexOf(s) >= 0 ? SLOTS[ORDER.indexOf(s)] : OTHER)
export const usd = (n) => (n == null ? '—' : n === 0 ? '$0' : n < 0.01 ? '$' + n.toFixed(4) : n < 100 ? '$' + n.toFixed(2) : '$' + Math.round(n).toLocaleString('en-US'))
const day = (d) => new Date(d + 'T12:00:00Z').toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
const when = (iso) => new Date(iso).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })
const RANGES = [[1, 'Today'], [7, '7 days'], [30, '30 days'], [90, '90 days'], [0, 'All time']]

export default function Usage() {
  const [days, setDays] = useState(() => +(localStorage.getItem('om-usage-days') || 30))
  const [source, setSource] = useNav('source', '')
  const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const load = () => api(`/usage?days=${days}${source ? '&source=' + source : ''}`).then(setD).catch(setErr)
  useEffect(() => { localStorage.setItem('om-usage-days', days); load() }, [days, source])
  if (!d) return <Loading err={err} />
  const share = (c) => (d.period.cost ? Math.round(c / d.period.cost * 100) : 0)
  return <div className="stack">
    <div className="between"><h1 className="h1">Claude usage and cost <Hint id="usage"><span className="hp">Every Claude call the app makes is counted here with its cost; click a feature to see its calls.</span><span className="hp">To pay less: set a <b>Daily limit</b> below, and pick cheaper models in Settings → <b>Claude models</b>. Newsletters, invites and junk are never summarized by Claude; short conversations wait for your click.</span></Hint></h1>
      <div className="pills" role="group" aria-label="Period">{RANGES.map(([v, l]) =>
        <button key={v} className={'pill' + (days === v ? ' on' : '')} onClick={() => setDays(v)}>{l}</button>)}</div></div>

    <div className="kpis">
      <Kpi label="All time" value={usd(d.total.cost)} sub={`${fmtN(d.total.calls)} calls`} />
      <Kpi label="This month" value={usd(d.month.cost)} sub={`${fmtN(d.month.calls)} calls`} />
      <Kpi label="Today" value={usd(d.today.cost)} sub={`${fmtN(d.today.calls)} calls`} />
      <Kpi label={days === 1 ? 'Selected: today' : days ? `Last ${days} days` : 'Selected period'} value={usd(d.period.cost)}
        sub={`${fmtN(d.period.calls)} calls · avg ${usd(d.period.calls ? d.period.cost / d.period.calls : 0)}`} />
    </div>
    <Credit c={d.credit} onSaved={load} />
    <Limit limit={d.daily_limit} today={d.today.cost} onSaved={load} />

    <div className="card"><p className="cap">Cost per day, by feature</p><DayBars data={d.by_day} sources={d.sources} /></div>

    <div className="cols">
      <div className="wide stack">
        <div className="card"><p className="cap">Where the money goes — features</p>
          <HBars split={false} unit="USD" rows={d.by_source.map((s) => ({ label: s.label, sub: `${share(s.cost)}% · ${s.calls} calls`,
            total: s.cost, color: colorOf(s.key), onClick: () => setSource(source === s.key ? '' : s.key) }))} fmt={usd} /></div>
      </div>
      <div className="stack">
        <div className="card"><p className="cap">By model</p>
          <HBars split={false} unit="USD" fmt={usd} rows={d.by_model.map((m) => ({ label: m.label, sub: `${share(m.cost)}% · ${m.calls} calls`, total: m.cost }))} /></div>
        <div className="card"><p className="cap">Inside the calls — what is paid for</p><Parts parts={d.parts} /></div>
        <div className="card"><p className="cap">Prices used (USD per 1M tokens)</p>
          <table className="mini"><thead><tr><th>Model</th><th>Input</th><th>Output</th><th>Cache read</th></tr></thead><tbody>
            {Object.entries(d.prices).map(([m, p]) => <tr key={m}><td>{m}</td><td>${p.input}</td><td>${p.output}</td><td>${p.cache_read}</td></tr>)}
          </tbody></table>
          <p className="meta">Cache write 1.25 × input · web search $10 per 1,000. The cost is fixed on each call when it returns.</p></div>
      </div>
    </div>

    <div className="card"><p className="cap">Features</p><FeatureGrid rows={d.by_source} share={share} pick={setSource} picked={source} /></div>
    <Calls rows={d.calls} source={source} label={d.sources[source] || source} clear={() => setSource('')} />
  </div>
}

// Daily limit for automatic calls (D85): card summaries, briefs on open and My assistant stop for the day at the limit
function Limit({ limit, today, onSaved }) {
  const [edit, setEdit] = useState(false); const [v, setV] = useState(''); const [err, setErr] = useState('')
  if (limit == null) return null
  const save = (amount) => post('/usage/daily-limit', { amount }).then(() => { setEdit(false); setErr(''); onSaved() }).catch((e) => setErr(e.message))
  const hit = today >= limit
  return <div className="card" aria-label="Daily limit">
    <div className="between"><p className="cap" style={{ margin: 0 }}>Daily limit</p>
      {!edit && <button className="btn2 small" onClick={() => { setV(String(limit)); setEdit(true) }}>Change</button>}</div>
    <div><b>{usd(limit)}</b> a day · today {usd(today)}{hit && <b className="err"> · reached</b>}</div>
    <span className="meta">When today's cost reaches it, the app stops calling Claude by itself (card summaries, conversation
      summaries on open, My assistant) until tomorrow. What you click still runs: Summarize, Write the draft, Ask Claude, topic briefs.
      $0 = only what you click.</span>
    {edit && <form className="row" onSubmit={(e) => { e.preventDefault(); save(v) }}>
      <label className="sr" htmlFor="dlimit">Daily limit in dollars</label>
      <input id="dlimit" className="inp" inputMode="decimal" style={{ maxWidth: 120 }} value={v} onChange={(e) => setV(e.target.value)} autoFocus />
      <button className="btn small">Save</button><button type="button" className="btn2 small" onClick={() => setEdit(false)}>Cancel</button>
      <button type="button" className="btn2 small" onClick={() => save(null)}>Default ($1)</button></form>}
    {err && <span className="err">{err}</span>}
  </div>
}

function Credit({ c, onSaved }) {
  const [edit, setEdit] = useState(false); const [v, setV] = useState(''); const [err, setErr] = useState('')
  const save = (amount) => post('/usage/credit', { amount }).then(() => { setEdit(false); setErr(''); onSaved(); window.dispatchEvent(new Event('om-usage')) })
    .catch((x) => setErr(x.message))
  const pct = c && c.amount ? Math.min(100, Math.max(0, c.spent / c.amount * 100)) : 0
  return <div className="card stack">
    <div className="between"><p className="cap" style={{ margin: 0 }}>Credit</p>
      {!edit && <button className="btn2 small" onClick={() => { setV(c ? String(c.left.toFixed(2)) : ''); setEdit(true) }}>{c ? 'Update credit' : 'Set my credit'}</button>}</div>
    {c ? <>
      <div className="between"><span><b style={{ fontSize: 18 }}>{usd(c.left)}</b> left</span>
        <span className="meta">{usd(c.spent)} spent of {usd(c.amount)} since {when(c.since)}</span></div>
      <div className="creditbar" role="img" aria-label={`${Math.round(pct)}% of the credit used`}><span style={{ width: pct + '%' }} className={pct > 85 ? 'low' : ''} /></div>
    </> : <span className="meta">Type the credit on your Anthropic account (Console → Billing) and the app counts down from it. Anthropic doesn't let an app read the balance itself.</span>}
    {edit && <form className="row" style={{ gap: 6 }} onSubmit={(e) => { e.preventDefault(); save(v) }}>
      <label className="sr" htmlFor="credit">Credit in dollars</label>
      <input id="credit" className="inp" inputMode="decimal" style={{ maxWidth: 140 }} value={v} onChange={(e) => setV(e.target.value)} placeholder="e.g. 50" autoFocus />
      <button className="btn small">Save</button><button type="button" className="btn2 small" onClick={() => setEdit(false)}>Cancel</button>
      {c && <button type="button" className="btn2 small" onClick={() => save(null)}>Stop tracking</button>}</form>}
    {err && <div className="err">{err}</div>}
  </div>
}

// Stacked bars per day: one segment per feature (fixed order, 2px gaps), rounded top on the column. Hover a day.
function DayBars({ data, sources }) {
  const [hi, setHi] = useState(null)
  const keys = useMemo(() => {
    const seen = new Set(data.flatMap((x) => Object.keys(x.by_source)))
    return [...ORDER.filter((k) => seen.has(k)), ...[...seen].filter((k) => !ORDER.includes(k))]
  }, [data])
  if (!data.some((x) => x.cost > 0)) return <div className="empty">No Claude calls in this period</div>
  const H = 170; const W = 640; const max = Math.max(...data.map((x) => x.cost)); const gw = W / data.length
  const bw = Math.max(3, Math.min(22, gw - 4)); const every = Math.ceil(data.length / 10)
  const cur = hi != null ? data[hi] : null
  return <div>
    <div className="between"><Legend items={keys.map((k) => [colorOf(k), sources[k] || k])} /></div>
    <div className="meta readout" style={{ minHeight: 18 }}>{cur ? <><b>{day(cur.day)}: {usd(cur.cost)}</b> · {cur.calls} calls
      {keys.filter((k) => cur.by_source[k]).map((k) => <span key={k}> · <i className="sw" style={{ background: colorOf(k) }} />{sources[k] || k} {usd(cur.by_source[k])}</span>)}</>
      : 'Hover a day'}</div>
    <svg viewBox={`0 0 ${W} ${H + 20}`} className="chart" role="img" aria-label="Cost per day by feature" onMouseLeave={() => setHi(null)}>
      {[0.5, 1].map((f) => <line key={f} x1="0" x2={W} y1={H - f * H} y2={H - f * H} className="grid" />)}
      <text x="2" y="10" className="tick">{usd(max)}</text>
      {data.map((x, i) => {
        const cx = i * gw + (gw - bw) / 2; let y = H
        const segs = keys.filter((k) => x.by_source[k] > 0).map((k) => {
          const h = Math.max(1, x.by_source[k] / max * H); const s = { k, y: y - h, h }; y -= h; return s
        })
        return <g key={x.day} onMouseEnter={() => setHi(i)}>
          <rect x={i * gw} y="0" width={gw} height={H} fill={hi === i ? 'rgba(92,53,168,.10)' : 'transparent'} />
          {segs.map((s, j) => j === segs.length - 1
            ? <path key={s.k} d={top(cx, s.y + s.h - (j ? 2 : 0), bw, s.h - (j ? 2 : 0))} fill={colorOf(s.k)} />
            : <rect key={s.k} x={cx} y={s.y + (j ? 2 : 0)} width={bw} height={Math.max(0.5, s.h - (j ? 2 : 0))} fill={colorOf(s.k)} />)}
          {i % every === 0 && <text x={i * gw + gw / 2} y={H + 14} textAnchor="middle" className="tick">{day(x.day)}</text>}
        </g>
      })}
      <line x1="0" x2={W} y1={H} y2={H} className="axis" />
    </svg>
  </div>
}
function top(x, base, w, h) {
  if (h <= 0) return ''
  const r = Math.min(4, w / 2, h)
  return `M${x},${base}V${base - h + r}Q${x},${base - h} ${x + r},${base - h}H${x + w - r}Q${x + w},${base - h} ${x + w},${base - h + r}V${base}Z`
}

function Parts({ parts }) {
  const tot = parts.reduce((s, p) => s + p.cost, 0)
  if (!tot) return <div className="empty">Nothing yet</div>
  const C = { Input: '#257de0', Output: '#f47230', Cache: '#00b894', 'Web search': '#f2a600' }
  return <div className="compare">
    <div className="stackbar" role="img" aria-label={parts.map((p) => `${p.key} ${Math.round(p.cost / tot * 100)}%`).join(', ')}>
      {parts.filter((p) => p.cost > 0).map((p) => <span key={p.key} style={{ width: (p.cost / tot * 100) + '%', background: C[p.key] }} />)}</div>
    <table className="mini"><tbody>{parts.map((p) => <tr key={p.key}><td><i className="sw" style={{ background: C[p.key] }} />{p.key}</td>
      <td>{usd(p.cost)}</td><td>{Math.round(p.cost / tot * 100)}%</td></tr>)}</tbody></table>
    <p className="meta">Output (what Claude writes, thinking included) costs 5 × input per token.</p>
  </div>
}

function FeatureGrid({ rows, share, pick, picked }) {
  if (!rows.length) return <div className="empty">No calls</div>
  return <div className="tblwrap"><table className="tbl"><thead><tr><th>Feature</th><th className="r">Calls</th><th className="r">Cost</th>
    <th className="r">Share</th><th className="r">Avg / call</th><th className="r">Tokens in</th><th className="r">Tokens out</th><th className="r">Cache read</th><th className="r">Web searches</th></tr></thead>
    <tbody>{rows.map((r) => <tr key={r.key} style={picked === r.key ? { background: 'var(--tint)' } : null}>
      <td><i className="sw" style={{ background: colorOf(r.key) }} /><button className="lnk" onClick={() => pick(picked === r.key ? '' : r.key)}>{r.label}</button></td>
      <td className="r">{fmtN(r.calls)}</td><td className="r"><b>{usd(r.cost)}</b></td><td className="r">{share(r.cost)}%</td><td className="r">{usd(r.avg)}</td>
      <td className="r">{fmtN(r.input_tokens)}</td><td className="r">{fmtN(r.output_tokens)}</td><td className="r">{fmtN(r.cache_read)}</td><td className="r">{r.web_searches || ''}</td></tr>)}</tbody></table></div>
}

const COLS = [['at', 'When'], ['label', 'Feature'], ['detail', 'About'], ['model', 'Model'], ['input_tokens', 'In'], ['output_tokens', 'Out'], ['cache_read', 'Cache'], ['cost_usd', 'Cost']]
function Calls({ rows, source, label, clear }) {
  const [sort, setSort] = useState(['at', -1]); const [all, setAll] = useState(false)
  const sorted = useMemo(() => [...rows].sort((a, b) => {
    const [k, dir] = sort; const x = a[k] ?? ''; const y = b[k] ?? ''
    return (x < y ? -1 : x > y ? 1 : 0) * dir
  }), [rows, sort])
  const csv = () => {
    const lines = [COLS.map((c) => c[1]).join(','), ...sorted.map((r) => COLS.map(([k]) => JSON.stringify(r[k] ?? '')).join(','))]
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/csv' })); a.download = 'claude-usage.csv'; a.click()
  }
  return <div className="card stack">
    <div className="between"><p className="cap" style={{ margin: 0 }}>Calls{source && <> — {label} <button className="lnk" onClick={clear}>show all</button></>}
      <span className="meta"> · {rows.length}{rows.length === 500 ? ' newest' : ''}</span></p>
      {rows.length > 0 && <button className="btn2 small" onClick={csv}>Download CSV</button>}</div>
    {!rows.length ? <div className="empty">No calls</div> : <div className="tblwrap"><table className="tbl"><thead><tr>
      {COLS.map(([k, l]) => <th key={k} className={['input_tokens', 'output_tokens', 'cache_read', 'cost_usd'].includes(k) ? 'r' : ''}>
        <button className="sortbtn" onClick={() => setSort([k, sort[0] === k ? -sort[1] : (k === 'at' || k === 'cost_usd' ? -1 : 1)])}>
          {l}{sort[0] === k ? (sort[1] > 0 ? ' ▲' : ' ▼') : ''}</button></th>)}</tr></thead>
      <tbody>{(all ? sorted : sorted.slice(0, 50)).map((r) => <tr key={r.id}><td style={{ whiteSpace: 'nowrap' }}>{when(r.at)}</td>
        <td style={{ whiteSpace: 'nowrap' }}><i className="sw" style={{ background: colorOf(r.source) }} />{r.label}</td><td>{r.detail}</td><td className="meta">{r.model}</td>
        <td className="r">{fmtN(r.input_tokens)}</td><td className="r">{fmtN(r.output_tokens)}</td><td className="r">{fmtN(r.cache_read)}</td>
        <td className="r"><b>{usd(r.cost_usd)}</b>{r.web_searches ? <span className="meta"> · {r.web_searches} web</span> : null}</td></tr>)}</tbody></table></div>}
    {!all && rows.length > 50 && <button className="btn2 small" onClick={() => setAll(true)}>Show all {rows.length} calls</button>}
  </div>
}

// Side-menu tile: running total, this month, credit left. Refreshes every minute and after a route change.
export function UsageTile({ onPick }) {
  const [t, setT] = useState(null)
  useEffect(() => {
    const f = () => api('/usage/tile').then(setT).catch(() => {})
    f(); const id = setInterval(f, 60000)
    window.addEventListener('hashchange', f); window.addEventListener('om-usage', f)
    return () => { clearInterval(id); window.removeEventListener('hashchange', f); window.removeEventListener('om-usage', f) }
  }, [])
  if (!t) return null
  const c = t.credit; const pct = c && c.amount ? Math.min(100, Math.max(0, c.spent / c.amount * 100)) : 0
  return <button className="usagetile" onClick={() => { window.location.hash = '/usage'; onPick && onPick() }}
    title="Claude usage and cost — click for the breakdown">
    <span className="meta">Claude cost</span>
    <span className="usagev">{usd(t.total.cost)}</span>
    <span className="meta">This month {usd(t.month.cost)} · today {usd(t.today.cost)}</span>
    {t.daily_limit != null && t.today.cost >= t.daily_limit && <span className="meta err" title="Automatic Claude calls wait until tomorrow; what you click still runs">Daily limit reached</span>}
    {c && <><span className="creditbar"><span style={{ width: pct + '%' }} className={pct > 85 ? 'low' : ''} /></span>
      <span className="meta">{usd(c.left)} credit left</span></>}
  </button>
}
