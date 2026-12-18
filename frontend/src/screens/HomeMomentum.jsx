import React, { useEffect, useState } from 'react'
import { api } from '../lib.js'
import { Hint } from '../App.jsx'
import { Legend } from './charts.jsx'

// Home momentum (as traceability-matrix defect Momentum): is my backlog growing or am I closing it?
// One item = an open task, or a conversation waiting for me; a conversation with a task counts once (home.momentum).
// The user picks the charts with ＋ Add chart; the choice is kept in this browser.
const PURPLE = '#5C35A8'; const LIGHT = '#b9aedb'; const ORANGE = '#f47230'; const BLUE = '#257de0'; const GREEN = '#1baf7a'; const RED = '#b3261e'
const KEY = 'om-home-momentum'
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const lbl = (iso) => { const [, m, d] = iso.split('-').map(Number); return `${d} ${MONTHS[m - 1]}` }
const PERIODS = [['30', 30], ['90', 90], ['180', 180]]

export const sma = (a, n) => { let s = 0; return a.map((v, i) => { s += v; if (i >= n) s -= a[i - n]; return i < n - 1 ? null : s / n }) }
export const ema = (a, n) => { const k = 2 / (n + 1); let e = null; return a.map((v) => (e = e == null ? v : v * k + e * (1 - k))) }
export function macd(a, f = 12, s = 26, g = 9) {
  const F = ema(a, f); const S = ema(a, s); const line = F.map((v, i) => v - S[i]); const sig = ema(line, g)
  return { line, sig, hist: line.map((v, i) => v - sig[i]) }
}
export function weeks(days) {         // Sunday-start weeks of the open count: start, highest, lowest, end
  const out = []; let cur = null
  days.forEach((d, i) => {
    const [y, m, dd] = d.day.split('-').map(Number)
    if (!cur || new Date(y, m - 1, dd).getDay() === 0) {
      const prev = i ? days[i - 1].open : d.open
      cur = { start: d.day, o: prev, h: prev, l: prev, c: d.open, net: 0 }; out.push(cur)
    }
    cur.h = Math.max(cur.h, d.open); cur.l = Math.min(cur.l, d.open); cur.c = d.open; cur.net += d.closed - d.new
  })
  return out
}

const W = 600; const H = 200; const L = 38; const R = 10; const T = 12; const B = 28
function Frame({ min = 0, max, n, labelAt, label, children }) {
  if (max <= min) max = min + 1
  const y = (v) => T + (H - T - B) * (1 - (v - min) / (max - min))
  const x = (i) => L + (W - L - R) * (i + 0.5) / n
  const ticks = min < 0 ? [min, 0, max] : [0, max / 2, max]
  const every = Math.max(1, Math.ceil(n / 7)); const at = []
  for (let i = n - 1; i >= 0; i -= every) at.push(i)
  return <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img" aria-label={label}>
    {ticks.map((v) => <g key={v}><line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className={v === 0 && min < 0 ? 'axis' : 'grid'} />
      <text x={L - 6} y={y(v) + 4} textAnchor="end" className="tick">{Number.isInteger(v) ? v : v.toFixed(1)}</text></g>)}
    {at.map((i) => <text key={i} x={x(i)} y={H - 8} textAnchor="middle" className="tick">{labelAt(i)}</text>)}
    {children(x, y, (W - L - R) / n)}
  </svg>
}
const pts = (vals, x, y) => vals.map((v, i) => (v == null ? null : `${x(i).toFixed(1)},${y(v).toFixed(1)}`)).filter(Boolean).join(' ')
const nice = (v) => { if (v <= 5) return 5; const p = 10 ** Math.floor(Math.log10(v)); return Math.ceil(v / p * 2) / 2 * p }

// Each chart gets the whole series (averages start with real values) and the number of days to show.
function Backlog({ s, n }) {
  const open = s.map((d) => d.open); const avg = sma(open, 7); const cut = s.length - n
  const v = open.slice(cut); const a = avg.slice(cut); const first = v[0]; const last = v[v.length - 1]
  const diff = last - first
  return <><div className={'meta' + (diff > 0 ? ' bad' : '')}>{diff > 0 ? `▲ Growing: ${diff} more open than ${n} days ago` : diff < 0 ? `▼ Closing: ${-diff} fewer open than ${n} days ago` : '■ Flat'} · now {last}</div>
    <Legend items={[[PURPLE, 'Open at day end'], [LIGHT, '7-day average']]} />
    <Frame max={nice(Math.max(...v))} n={n} labelAt={(i) => lbl(s[cut + i].day)} label={`Open items, last ${n} days, from ${first} to ${last}`}>
      {(x, y) => <><polyline points={pts(a, x, y)} fill="none" stroke={LIGHT} strokeWidth="3" />
        <polyline points={pts(v, x, y)} fill="none" stroke={PURPLE} strokeWidth="1.6" /></>}</Frame></>
}

function Flow({ s, n }) {
  const cut = s.length - n
  const nw = sma(s.map((d) => d.new), 7).slice(cut); const cl = sma(s.map((d) => d.closed), 7).slice(cut)
  const tn = s.slice(cut).reduce((t, d) => t + d.new, 0); const tc = s.slice(cut).reduce((t, d) => t + d.closed, 0)
  return <><div className={'meta' + (tn > tc ? ' bad' : '')}>{n} days: {tn} new, {tc} closed · {tn > tc ? `${tn - tc} more in than out` : tn < tc ? `${tc - tn} more closed than came in` : 'in = out'}</div>
    <Legend items={[[BLUE, 'New per day (7-day avg)'], [ORANGE, 'Closed per day (7-day avg)']]} />
    <Frame max={nice(Math.max(1, ...nw, ...cl))} n={n} labelAt={(i) => lbl(s[cut + i].day)} label={`New and closed per day, last ${n} days`}>
      {(x, y) => <><polyline points={pts(nw, x, y)} fill="none" stroke={BLUE} strokeWidth="2" />
        <polyline points={pts(cl, x, y)} fill="none" stroke={ORANGE} strokeWidth="2" /></>}</Frame></>
}

function Turn({ s, n }) {
  const cut = s.length - n; const m = macd(s.map((d) => d.new - d.closed))
  const line = m.line.slice(cut); const sig = m.sig.slice(cut); const hist = m.hist.slice(cut)
  const lim = nice(Math.max(0.5, ...line.map(Math.abs), ...sig.map(Math.abs), ...hist.map(Math.abs)))
  const now = hist[hist.length - 1]
  return <><div className={'meta' + (now > 0 ? ' bad' : '')}>{now > 0 ? '▲ Turning up: the backlog is starting to grow' : '▼ Turning down: you are catching up'}</div>
    <Legend items={[[PURPLE, 'Trend (12-day − 26-day avg of new − closed)'], [ORANGE, 'Signal (9-day)']]} />
    <Frame min={-lim} max={lim} n={n} labelAt={(i) => lbl(s[cut + i].day)} label="Trend turning: above zero the backlog grows, below it shrinks">
      {(x, y, w) => <>{hist.map((v, i) => <rect key={i} x={x(i) - w * 0.35} width={w * 0.7} y={Math.min(y(v), y(0))} height={Math.abs(y(v) - y(0))} fill={v > 0 ? RED : GREEN} opacity=".35" />)}
        <polyline points={pts(line, x, y)} fill="none" stroke={PURPLE} strokeWidth="1.8" />
        <polyline points={pts(sig, x, y)} fill="none" stroke={ORANGE} strokeWidth="1.4" /></>}</Frame></>
}

function Candles({ s, n }) {
  const w = weeks(s.slice(s.length - n)); const max = nice(Math.max(...w.map((k) => k.h)))
  const min = Math.max(0, Math.min(...w.map((k) => k.l)) - 5)
  return <><Legend items={[[RED, 'Week ended higher (grew)'], [GREEN, 'Week ended lower (closed)']]} />
    <Frame min={min} max={max} n={w.length} labelAt={(i) => lbl(w[i].start)} label="Open items per week: start, highest, lowest, end">
      {(x, y, bw) => w.map((k, i) => { const up = k.c > k.o; const c = up ? RED : k.c < k.o ? GREEN : '#888'
        return <g key={k.start}><title>{`Week of ${lbl(k.start)}: start ${k.o}, highest ${k.h}, lowest ${k.l}, end ${k.c}`}</title>
          <line x1={x(i)} x2={x(i)} y1={y(k.h)} y2={y(k.l)} stroke={c} />
          <rect x={x(i) - bw * 0.3} width={bw * 0.6} y={y(Math.max(k.o, k.c))} height={Math.max(1.5, Math.abs(y(k.o) - y(k.c)))} fill={c} /></g> })}</Frame></>
}

function Net({ s, n }) {
  const w = weeks(s.slice(s.length - n)); const lim = nice(Math.max(1, ...w.map((k) => Math.abs(k.net))))
  return <><Legend items={[[GREEN, 'Closed more than came in'], [RED, 'More came in than closed']]} />
    <Frame min={-lim} max={lim} n={w.length} labelAt={(i) => lbl(w[i].start)} label="Net per week: closed minus new">
      {(x, y, bw) => w.map((k, i) => <g key={k.start}><title>{`Week of ${lbl(k.start)}: ${k.net >= 0 ? '+' : ''}${k.net}`}</title>
        <rect x={x(i) - bw * 0.35} width={bw * 0.7} y={Math.min(y(k.net), y(0))} height={Math.max(1, Math.abs(y(k.net) - y(0)))} fill={k.net >= 0 ? GREEN : RED} /></g>)}</Frame></>
}

export const MOMENTUM = {
  backlog: { title: 'Backlog: growing or closing', C: Backlog },
  flow: { title: 'New vs closed, smoothed', C: Flow },
  turn: { title: 'Trend turning', C: Turn },
  candles: { title: 'Backlog per week', C: Candles },
  net: { title: 'Net closed per week', C: Net },
}
const saved = () => { try { const x = JSON.parse(localStorage.getItem(KEY)); if (x && Array.isArray(x.charts)) return x } catch {} return { charts: ['backlog', 'turn'], days: 90 } }

export default function HomeMomentum() {
  const [m, setM] = useState(null); const [err, setErr] = useState(null); const [cfg, setCfgRaw] = useState(saved); const [adding, setAdding] = useState(false)
  const setCfg = (c) => { try { localStorage.setItem(KEY, JSON.stringify(c)) } catch {} setCfgRaw(c) }
  useEffect(() => { api('/home/momentum').then(setM).catch(setErr) }, [])
  const free = Object.keys(MOMENTUM).filter((k) => !cfg.charts.includes(k))
  const n = m ? Math.min(cfg.days, m.days.length) : 0
  return <section id="home-momentum" className="stack" style={{ gap: 8 }}>
    <div className="between" style={{ alignItems: 'center' }}>
      <h2 className="h2">Momentum <Hint id="home-momentum"><span className="hp">Is your backlog growing, or are you closing it? One item = an open task or a conversation waiting for your answer; a conversation with a task counts once, as the task.</span><span className="hp">Approximate: an email archived in Gmail without a reply has no close date and counts as closed the day it came.</span></Hint></h2>
      <div className="row" style={{ gap: 6 }}>
        <div className="pills" role="group" aria-label="Period">{PERIODS.map(([l, d]) => <button key={d} className={'pill' + (cfg.days === d ? ' on' : '')} aria-pressed={cfg.days === d} onClick={() => setCfg({ ...cfg, days: d })}>{l} days</button>)}</div>
        {free.length > 0 && <span style={{ position: 'relative' }}><button className="lnk" aria-expanded={adding} onClick={() => setAdding(!adding)}>＋ Add chart</button>
          {adding && <div className="card stack" style={{ position: 'absolute', right: 0, top: '100%', zIndex: 5, gap: 2, minWidth: 220 }}>
            {free.map((k) => <button key={k} className="lnk" style={{ textAlign: 'left' }} onClick={() => { setCfg({ ...cfg, charts: [...cfg.charts, k] }); setAdding(false) }}>{MOMENTUM[k].title}</button>)}</div>}</span>}
      </div>
    </div>
    {err && <div className="err">Momentum did not load: {err.message}</div>}
    <div className="homecharts momcharts">
      {cfg.charts.filter((k) => MOMENTUM[k]).map((k) => { const { title, C } = MOMENTUM[k]
        return <div key={k} className="card stack" style={{ gap: 4 }}>
          <div className="between"><h3 className="h2">{title}</h3><button className="lnk" aria-label={`Remove ${title}`} title="Remove this chart" onClick={() => setCfg({ ...cfg, charts: cfg.charts.filter((x) => x !== k) })}>×</button></div>
          {m ? <C s={m.days} n={n} /> : <div className="empty">Loading…</div>}</div> })}
    </div>
  </section>
}
