import React, { useState } from 'react'
import { hours } from '../lib.js'
import { go } from '../App.jsx'
import { C_IN, C_OUT, HBars, Legend } from './charts.jsx'

// Home: scorecards and charts above the lists. Lists come with /api/home, the rest with /api/home/stats (loads after).
const C_TASK = '#5C35A8'; const C_REM = '#1baf7a'     // validated pair; every column is also labelled
const date = (iso) => { const [y, m, d] = iso.split('-').map(Number); return new Date(y, m - 1, d) }
const fmt = (iso, o) => date(iso).toLocaleDateString('en-US', o)
const full = (iso) => fmt(iso, { weekday: 'short', month: 'short', day: 'numeric' })
const daysSince = (ms) => { const [y, m, d] = new Date(ms).toLocaleDateString('en-CA', { timeZone: 'America/New_York' }).split('-').map(Number); return Date.UTC(y, m - 1, d) }
const age = (ms, today) => { const t = date(today); return Math.max(0, Math.round((Date.UTC(t.getFullYear(), t.getMonth(), t.getDate()) - daysSince(ms)) / 86400000)) }
const show = (id) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
const pl = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`

function Score({ label, value, sub, bad, onClick }) {
  return <button className="kpi" onClick={onClick}><span className="kpiv">{value ?? '…'}</span><span className="kpil">{label}</span><span className={'meta' + (bad ? ' bad' : '')}>{sub || '\u00a0'}</span></button>
}

export function HomeScores({ d, st, view, tasks, rems, emails }) {
  const late = tasks.filter((k) => k.due_date && k.due_date < d.today).length
  const oldest = emails.length ? Math.max(...emails.map((e) => age(e.date_ms, d.today))) : 0
  const on = view === 'today' ? 'today' : 'this week'
  const a = st?.reply_h; const b = st?.reply_prev_h
  const diff = a != null && b ? Math.round((a - b) / b * 100) : null
  const speed = !st ? '' : a == null ? 'No replies in 7 days' : diff == null ? 'Median, last 7 days'
    : Math.abs(diff) < 5 ? '■ Same as the 7 days before' : diff < 0 ? `▼ ${-diff}% faster than before` : `▲ ${diff}% slower than before`
  return <div className="kpis homescores">
    <Score label="Critical tasks" value={tasks.length} sub={late ? `⚠ ${late} overdue` : 'None overdue'} bad={late > 0} onClick={() => show('home-tasks')} />
    <Score label="Reminders" value={rems.length} sub={on} onClick={() => show('home-reminders')} />
    <Score label="Important emails" value={emails.length} sub={emails.length ? (oldest ? `Oldest waits ${pl(oldest, 'day')}` : 'All from today') : 'All clear'} onClick={() => show('home-emails')} />
    <Score label="Inbox to review" value={st?.inbox} sub="Conversations, last 14 days" onClick={() => go('/review')} />
    <Score label="Overlooked" value={st?.overlooked} sub="Nobody answered, this year" onClick={() => go('/insights?tab=overlooked')} />
    <Score label="Waiting on them" value={st?.waiting} sub={st?.longest_wait ? `Longest ${pl(st.longest_wait, 'day')}` : ''} onClick={() => go('/insights?tab=waiting')} />
    <Score label="Tasks done" value={st?.done_week} sub="Last 7 days" onClick={() => go('/tasks')} />
    <Score label="Your reply time" value={st ? hours(a) : null} sub={speed} bad={diff >= 5} onClick={() => go('/insights?tab=me')} />
  </div>
}

function bar(x, base, w, h) {
  if (h <= 0) return ''
  const r = Math.min(4, w / 2, h)
  return `M${x},${base}V${base - h + r}Q${x},${base - h} ${x + r},${base - h}H${x + w - r}Q${x + w},${base - h} ${x + w},${base - h + r}V${base}Z`
}

// Two bars per day. Point at / tap / tab to a day for its numbers; `numbers` writes them on the bars (few days only).
function DayBars({ title, data, series, numbers, every = 1, empty }) {
  const [hi, setHi] = useState(null)
  const W = 480; const H = 130; const top = 18; const gw = W / data.length; const bw = Math.min(16, gw / 2 - 2)
  const vals = data.map((r) => series.map((s) => r[s.key]))
  const sum = vals.flat().reduce((x, y) => x + y, 0)
  const max = Math.max(1, ...vals.flat())
  const say = (r) => `${full(r.day)}: ` + series.map((s) => `${r[s.key]} ${s.name.toLowerCase()}`).join(' · ')
  return <div className="card">
    <div className="between"><h3 className="h2">{title}</h3><span className="meta readout" aria-live="polite">{hi != null ? say(data[hi]) : ''}</span></div>
    <Legend items={series.map((s) => [s.color, s.name])} />
    {!sum ? <div className="empty">{empty}</div> : <svg viewBox={`0 0 ${W} ${H + top + 20}`} className="chart" role="img" aria-label={`${title}. ${data.map(say).join('; ')}`} onMouseLeave={() => setHi(null)}>
      {[0.5, 1].map((f) => <line key={f} x1="0" x2={W} y1={top + H - f * H} y2={top + H - f * H} className="grid" />)}
      <line x1="0" x2={W} y1={top + H} y2={top + H} className="axis" />
      {!numbers && <text x="2" y={top - 4} className="tick">{max}</text>}
      {data.map((r, i) => {
        const x = i * gw + gw / 2
        return <g key={r.day} className="col" onMouseEnter={() => setHi(i)} onClick={() => setHi(i)}>
          <rect x={i * gw} y="0" width={gw} height={H + top + 20} fill={hi === i ? 'rgba(92,53,168,.08)' : 'transparent'} />
          {series.map((s, j) => {
            const h = r[s.key] / max * H; const bx = j ? x + 1 : x - bw - 1
            return <g key={s.key}><path d={bar(bx, top + H, bw, h)} fill={s.color} />
              {numbers && r[s.key] > 0 && <text x={bx + bw / 2} y={top + H - h - 4} textAnchor="middle" className="tick">{r[s.key]}</text>}</g>
          })}
          {(data.length - 1 - i) % every === 0 && <text x={x} y={top + H + 15} textAnchor="middle" className="tick">{numbers ? fmt(r.day, { weekday: 'short' }) + ' ' + date(r.day).getDate() : fmt(r.day, { month: 'numeric', day: 'numeric' })}</text>}
        </g>
      })}
    </svg>}
  </div>
}

const AGES = [['Today', 0, 0], ['1–2 days', 1, 2], ['3–6 days', 3, 6], ['7+ days', 7, 1e9]]

export function HomeCharts({ d, st }) {
  const ages = d.emails.map((e) => age(e.date_ms, d.today))
  return <div className="homecharts">
    {st ? <DayBars title="Next 7 days" data={st.ahead} numbers empty="Nothing due in the next 7 days." series={[{ key: 'tasks', name: 'Tasks due', color: C_TASK }, { key: 'reminders', name: 'Reminders', color: C_REM }]} /> : <div className="card empty">Loading…</div>}
    {st ? <DayBars title="Mail per day" data={st.mail} every={3} empty="No mail in the last 14 days." series={[{ key: 'in', name: 'Received', color: C_IN }, { key: 'out', name: 'Sent', color: C_OUT }]} /> : <div className="card empty">Loading…</div>}
    <div className="card stack" style={{ gap: 8 }}><h3 className="h2">Open tasks by priority</h3>
      {st && <HBars split={false} unit="open tasks" rows={Object.entries(st.open_tasks).map(([p, n]) => ({ label: { P1: 'P1 urgent', P2: 'P2 important', P3: 'P3 routine' }[p], total: n }))} />}</div>
    <div className="card stack" style={{ gap: 8 }}><h3 className="h2">Important emails: how long they wait</h3>
      <HBars split={false} rows={AGES.map(([label, a, b]) => ({ label, total: ages.filter((x) => x >= a && x <= b).length }))} /></div>
  </div>
}
