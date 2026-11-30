import React, { useState } from 'react'

// Small dependency-free charts (SVG / CSS). Two series always use the same pair: from them = blue, from me = orange
// (categorical slots 1-2, validated pair). Text stays in text colours; every chart has a legend or a readout line.
export const C_IN = '#257de0'
export const C_OUT = '#f47230'
export const fmtN = (n) => (n == null ? '—' : n >= 10000 ? (n / 1000).toFixed(n >= 100000 ? 0 : 1) + 'k' : n.toLocaleString('en-US'))
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
export const monthLabel = (m) => { const [y, mm] = m.split('-'); return MONTHS[+mm - 1] + ' ' + y.slice(2) }

export function Legend({ items }) {
  return <div className="legend">{items.map(([c, l]) => <span key={l}><i style={{ background: c }} />{l}</span>)}</div>
}

export function Kpi({ label, value, sub, onClick }) {
  const El = onClick ? 'button' : 'div'
  return <El className="kpi" onClick={onClick}><span className="kpiv">{value}</span><span className="kpil">{label}</span>{sub && <span className="meta">{sub}</span>}</El>
}

// Vertical paired bars per month (from them / from me). Hover a month for its numbers.
// `from` (YYYY-MM-DD): months before it were not scanned — shaded and faded, so a low bar there isn't read as "no mail".
export function MonthBars({ data, height = 160, from = null }) {
  const [hi, setHi] = useState(null)
  if (!data.length) return <div className="empty">No mail in this period</div>
  const max = Math.max(1, ...data.map((d) => Math.max(d.in, d.out)))
  const W = 640; const gw = W / data.length; const bw = Math.max(2, Math.min(14, gw / 2 - 3))
  const cur = hi != null ? data[hi] : null
  const every = Math.ceil(data.length / 12)
  const fromM = from ? from.slice(0, 7) : null
  const before = (m) => fromM && m < fromM
  const nBefore = fromM ? data.filter((d) => before(d.month)).length : 0
  return <div>
    <div className="between"><Legend items={[[C_IN, 'From them'], [C_OUT, 'From me']]} />
      <span className="meta readout">{cur ? `${monthLabel(cur.month)}: ${cur.in} from them · ${cur.out} from me · ${fmtN(cur.words_in + cur.words_out)} words${before(cur.month) ? ' · not scanned' : ''}` : 'Hover a month'}</span></div>
    <svg viewBox={`0 0 ${W} ${height + 20}`} className="chart" role="img" aria-label="Emails per month, from them and from me" onMouseLeave={() => setHi(null)}>
      {[0.5, 1].map((f) => <line key={f} x1="0" x2={W} y1={height - f * height} y2={height - f * height} className="grid" />)}
      {nBefore > 0 && <><rect x="0" y="0" width={nBefore * gw} height={height} fill="url(#notscanned)" />
        <defs><pattern id="notscanned" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="8" height="8" fill="#f4f2f8" /><line x1="0" y1="0" x2="0" y2="8" stroke="#e2dcef" strokeWidth="3" /></pattern></defs>
        <text x={nBefore * gw / 2} y={height / 2} textAnchor="middle" className="tick nsl">Not scanned</text></>}
      <line x1="0" x2={W} y1={height} y2={height} className="axis" />
      <text x="2" y="10" className="tick">{fmtN(max)}</text>
      {data.map((d, i) => {
        const x = i * gw + gw / 2; const hIn = (d.in / max) * height; const hOut = (d.out / max) * height
        return <g key={d.month} onMouseEnter={() => setHi(i)} opacity={before(d.month) ? 0.45 : 1}>
          <rect x={i * gw} y="0" width={gw} height={height} fill={hi === i ? 'rgba(92,53,168,.10)' : 'transparent'} />
          <path d={bar(x - bw - 1, height, bw, hIn)} fill={C_IN} />
          <path d={bar(x + 1, height, bw, hOut)} fill={C_OUT} />
          {i % every === 0 && <text x={x} y={height + 14} textAnchor="middle" className="tick">{monthLabel(d.month)}</text>}
        </g>
      })}
    </svg>
  </div>
}

// bar with 4px rounded top, flat on the baseline
function bar(x, base, w, h) {
  if (h <= 0) return ''
  const r = Math.min(4, w / 2, h)
  return `M${x},${base}V${base - h + r}Q${x},${base - h} ${x + r},${base - h}H${x + w - r}Q${x + w},${base - h} ${x + w},${base - h + r}V${base}Z`
}

// Horizontal bars; with `split` each bar is from them | from me with a 2px gap. rows: {label, sub, a, b, total, onClick}
export function HBars({ rows, split = true, unit = 'emails', fmt = fmtN }) {
  if (!rows.length) return <div className="empty">Nothing in this period</div>
  const max = Math.max(1, ...rows.map((r) => r.total))
  return <div className="hbars">
    {split && <Legend items={[[C_IN, 'From them'], [C_OUT, 'From me']]} />}
    {rows.map((r, i) => <div key={i} className="hbar" title={split ? `${r.label}: ${r.a} from them, ${r.b} from me` : `${r.label}: ${fmt(r.total)}${unit === 'USD' ? '' : ' ' + unit}`}>
      <div className="hbl">{r.onClick ? <button className="lnk" onClick={r.onClick}>{r.label}</button> : <span>{r.label}</span>}{r.sub && <span className="meta"> {r.sub}</span>}</div>
      <div className="hbt">
        <span className="hbtrack">{split
          ? <><span style={{ width: (r.a / max * 100) + '%', background: C_IN }} />{r.a > 0 && r.b > 0 && <span className="gap" />}<span style={{ width: (r.b / max * 100) + '%', background: C_OUT }} /></>
          : <span style={{ width: (r.total / max * 100) + '%', background: r.color || 'var(--purple)' }} />}</span>
        <span className="hbv">{fmt(r.total)}</span>
      </div>
    </div>)}
  </div>
}

// Two or three groups side by side: VIP vs not, internal vs external.
export function Compare({ groups }) {
  const tot = groups.reduce((s, g) => s + g.msgs, 0) || 1
  return <div className="compare">
    <div className="stackbar" role="img" aria-label={groups.map((g) => `${g.key} ${Math.round(g.msgs / tot * 100)}%`).join(', ')}>
      {groups.map((g, i) => <span key={g.key} style={{ width: (g.msgs / tot * 100) + '%', background: i ? '#b9a6e0' : 'var(--purple)' }} />)}
    </div>
    <table className="mini"><thead><tr><th /><th>People</th><th>Emails</th><th>Share</th><th>Words</th><th>Avg words</th></tr></thead><tbody>
      {groups.map((g, i) => <tr key={g.key}><td><i className="sw" style={{ background: i ? '#b9a6e0' : 'var(--purple)' }} />{g.key}</td><td>{g.people}</td>
        <td>{fmtN(g.msgs)}</td><td>{Math.round(g.msgs / tot * 100)}%</td><td>{fmtN(g.words)}</td><td>{g.avg_words}</td></tr>)}
    </tbody></table>
  </div>
}

// Weekday x hour heat map (one purple ramp, light -> dark).
export function Heat({ heat }) {
  const [hi, setHi] = useState(null)
  const max = Math.max(1, ...heat.flat())
  const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
  return <div>
    <div className="meta readout" style={{ marginBottom: 6 }}>{hi ? `${days[hi[0]]} ${hi[1]}:00–${hi[1] + 1}:00 · ${heat[hi[0]][hi[1]]} emails` : 'When mail is written (both ways). Hover a cell.'}</div>
    <div className="heat" onMouseLeave={() => setHi(null)}>
      <span />{Array.from({ length: 24 }, (_, h) => <span key={h} className="tick">{h % 3 === 0 ? h : ''}</span>)}
      {heat.map((row, d) => <React.Fragment key={d}><span className="tick">{days[d]}</span>
        {row.map((n, h) => <span key={h} className="cell" onMouseEnter={() => setHi([d, h])}
          style={{ background: n ? `rgba(92,53,168,${0.12 + 0.88 * n / max})` : 'var(--line)' }} aria-label={`${days[d]} ${h}:00 ${n}`} />)}
      </React.Fragment>)}
    </div>
  </div>
}

export function Health({ h, score }) {
  const cls = { strong: 'ok', steady: '', weak: 'warn' }[h]
  return <span className={'tag ' + cls} title={`Relationship score ${score} of 100`}>{h === 'strong' ? '▲' : h === 'weak' ? '▼' : '■'} {h} {score}</span>
}

export function Spark({ data }) {
  if (!data || data.length < 2) return null
  const max = Math.max(1, ...data.map((d) => d.in + d.out)); const W = 120; const H = 28
  const pts = data.map((d, i) => `${(i / (data.length - 1)) * W},${H - ((d.in + d.out) / max) * H}`).join(' ')
  return <svg width={W} height={H + 2} aria-hidden="true"><polyline points={pts} fill="none" stroke="var(--purple)" strokeWidth="2" strokeLinejoin="round" /></svg>
}
