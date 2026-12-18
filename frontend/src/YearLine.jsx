// A small line for the last 3 months: today on the right, a dot where the email is (R166).
// Older than 3 months → the dot sits on the left edge as a hollow ring.
const DAY = 86400000
const SPAN = 91 * DAY

export default function YearLine({ ms, width = 120 }) {
  if (!ms) return null
  const now = Date.now()
  const age = Math.max(0, now - ms)
  const older = age > SPAN
  const x = older ? 0 : 1 - age / SPAN               // 0 = 3 months ago, 1 = today
  const days = Math.round(age / DAY)
  const color = days <= 7 ? '#2E9E5B' : days <= 30 ? '#C9A227' : days <= 60 ? '#E08A2E' : '#C2453D'
  // month ticks: the 1st of each of the last 3 months
  const ticks = []
  const d = new Date(now)
  for (let k = 0; k < 4; k++) {
    const t = new Date(d.getFullYear(), d.getMonth() - k, 1).getTime()
    const tx = 1 - (now - t) / SPAN
    if (tx > 0) ticks.push({ tx, jan: new Date(t).getMonth() === 0, label: new Date(t).toLocaleDateString('en', { month: 'short' }) })
  }
  const title = older
    ? `Older than 3 months (${new Date(ms).toLocaleDateString()})`
    : `${days === 0 ? 'Today' : days + ' days ago'} — ${new Date(ms).toLocaleDateString()}`
  return (
    <span className="yearLine" data-x={x.toFixed(3)} title={title} style={{ width }}>
      <span className="yl-track" />
      {ticks.map((t, i) => (
        <span key={i} className={'yl-tick' + (t.jan ? ' yl-jan' : '')} style={{ left: `${t.tx * 100}%` }}
          title={t.label} />
      ))}
      <span className="yl-today" title="Today" />
      <span className={'yl-dot' + (older ? ' yl-older' : '')}
        style={{ left: `${x * 100}%`, background: older ? '#fff' : color, borderColor: color }} />
    </span>
  )
}
