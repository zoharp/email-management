// API client, date helpers and a tiny safe Markdown renderer (escapes HTML first; no raw HTML from mail or docs).

export async function api(path, opts = {}) {
  const r = await fetch('/api' + path, {
    credentials: 'same-origin',
    headers: opts.body ? { 'Content-Type': 'application/json' } : {},
    ...opts,
    body: opts.body ? JSON.stringify(opts.body) : undefined,
  })
  if (r.status === 401) { window.dispatchEvent(new Event('om-auth')); throw new Error('Sign in required') }
  const data = await r.json().catch(() => ({}))
  if (r.ok && opts.method && /^\/(topics|handling|sales|tasks\/\d+\/topics|assistant\/(rule|run|instructions|actions))\b/.test(path)) window.dispatchEvent(new Event('om-topics'))   // labels on every list (TopicTag.jsx)
  if (r.ok && opts.method && /^\/(orgs?|org-types|people)\b/.test(path) && !/\/brief$/.test(path)) window.dispatchEvent(new Event('om-crm'))   // customer tags (CustomerTag.jsx)
  if (!r.ok) throw Object.assign(new Error(data.detail || r.statusText), { status: r.status })
  return data
}
export const post = (p, body) => api(p, { method: 'POST', body })
export const patch = (p, body) => api(p, { method: 'PATCH', body })
export const put = (p, body) => api(p, { method: 'PUT', body })
export const del = (p) => api(p, { method: 'DELETE' })

const TZ = 'America/New_York'
export function fmtDate(ms, withTime = false) {
  if (!ms) return '—'
  const d = new Date(ms)
  const o = { timeZone: TZ, month: 'short', day: 'numeric' }
  if (d.getFullYear() !== new Date().getFullYear()) o.year = 'numeric'
  if (withTime) Object.assign(o, { hour: 'numeric', minute: '2-digit' })
  return d.toLocaleString('en-US', o)
}
// "today" / "yesterday" / "6 days ago" — calendar days in the app's time zone.
export function fmtAgo(ms) {
  if (!ms) return ''
  const day = (t) => { const [y, m, d] = new Date(t).toLocaleDateString('en-CA', { timeZone: TZ }).split('-').map(Number); return Date.UTC(y, m - 1, d) }
  const n = Math.round((day(Date.now()) - day(ms)) / 86400000)
  return n <= 0 ? 'today' : n === 1 ? 'yesterday' : `${n} days ago`
}
export const hours = (h) => (h == null ? '—' : h < 48 ? `${Math.round(h)} h` : `${(h / 24).toFixed(1)} d`)

export const ACTIONS = [
  ['reply', 'Draft reply'], ['follow', 'Follow up'], ['keep', 'Keep in Inbox'],
  ['latest', 'Keep latest / handle earlier'], ['handled', 'Move to 0. Handled'], ['trash', 'Trash'],
]
export const actionLabel = (a) => (ACTIONS.find((x) => x[0] === a) || [a, a])[1]

export function gmailLink(account, threadId) {
  return `https://mail.google.com/mail/u/?authuser=${encodeURIComponent(account || '')}#all/${threadId}`
}

function esc(s) { return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;') }
function inline(s) {
  return esc(s)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
    .replace(/(^|[^*])\*([^*]+)\*/g, '$1<i>$2</i>')
    .replace(/(^|[^\w])_([^_]+)_(?=[^\w]|$)/g, '$1<i>$2</i>')   // not inside names like ANTHROPIC_API_KEY
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/\[([^\]]+)\]\((#\/[\w\-/?=&]+)\)/g, '<a href="$2">$1</a>')   // in-app links, e.g. #/help/safety
}
// Lines that wrap (no blank line between them) join into one paragraph; an indented line under a list item continues it.
export function md(text) {
  const out = []; let list = null; let table = null; let para = null; let li = -1
  const flush = () => { if (para) { out.push(`<p>${inline(para.join(' '))}</p>`); para = null } }
  const close = () => { flush(); if (list) { out.push(`</${list}>`); list = null; li = -1 } if (table) { out.push('</table>'); table = null } }
  const item = (kind, s) => { flush(); if (list !== kind) { close(); out.push(`<${kind}>`); list = kind } li = out.length; out.push(`<li>${inline(s)}</li>`) }
  for (const raw of (text || '').split('\n')) {
    const line = raw.trimEnd()
    let m
    if ((m = line.match(/^(#{1,3})\s+(.*)/))) { close(); out.push(`<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`) }
    else if ((m = line.match(/^\s*[-*]\s+(.*)/))) item('ul', m[1])
    else if ((m = line.match(/^\s*\d+\.\s+(.*)/))) item('ol', m[1])
    else if (line.startsWith('|')) {
      if (/^\|[\s|:-]+\|$/.test(line)) continue
      if (!table) { close(); out.push('<table>'); table = true }
      out.push('<tr>' + line.slice(1, -1).split('|').map((c) => `<td>${inline(c.trim())}</td>`).join('') + '</tr>')
    }
    else if (!line.trim()) close()
    else if (list && li >= 0 && /^\s/.test(line)) out[li] = out[li].replace(/<\/li>$/, ' ' + inline(line.trim()) + '</li>')
    else { if (list || table) close(); (para = para || []).push(line.trim()) }
  }
  close()
  return out.join('\n')
}

// Gmail star types (label names from analysis.STAR_TYPES) -> icon + colour, as Gmail draws them.
const STAR_COLOR = { Yellow: '#F4B400', Orange: '#F57C00', Red: '#DB4437', Purple: '#8E44AD', Blue: '#0B57D0', Green: '#0F9D58' }
const STAR_ICON = { star: '★', bang: '!', guillemet: '»', check: '✓', info: 'i', question: '?' }
export function starStyle(label) {
  if (label === 'Starred') return { icon: '★', color: STAR_COLOR.Blue }
  const m = /^(Yellow|Orange|Red|Purple|Blue|Green) (star|bang|guillemet|check|info|question)$/.exec(label || '')
  return m ? { icon: STAR_ICON[m[2]], color: STAR_COLOR[m[1]] } : null
}

// R227: Review's period (Today, Last 7 days…): a Gmail update reads the Inbox mail in it first
export const syncBody = (extra = {}) => { let first = 'today'; try { first = localStorage.getItem('om-review-range') || 'today' } catch { /* private mode */ } return { ...extra, first } }
