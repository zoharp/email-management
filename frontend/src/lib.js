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
  if (!r.ok) throw new Error(data.detail || r.statusText)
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
    .replace(/_([^_]+)_/g, '<i>$1</i>')
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
}
export function md(text) {
  const out = []; let list = null; let table = null
  const close = () => { if (list) { out.push(`</${list}>`); list = null } if (table) { out.push('</table>'); table = null } }
  for (const raw of (text || '').split('\n')) {
    const line = raw.trimEnd()
    let m
    if ((m = line.match(/^(#{1,3})\s+(.*)/))) { close(); out.push(`<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`) }
    else if ((m = line.match(/^\s*[-*]\s+(.*)/))) { if (list !== 'ul') { close(); out.push('<ul>'); list = 'ul' } out.push(`<li>${inline(m[1])}</li>`) }
    else if ((m = line.match(/^\s*\d+\.\s+(.*)/))) { if (list !== 'ol') { close(); out.push('<ol>'); list = 'ol' } out.push(`<li>${inline(m[1])}</li>`) }
    else if (line.startsWith('|')) {
      if (/^\|[\s|:-]+\|$/.test(line)) continue
      if (!table) { close(); out.push('<table>'); table = true }
      out.push('<tr>' + line.slice(1, -1).split('|').map((c) => `<td>${inline(c.trim())}</td>`).join('') + '</tr>')
    }
    else if (!line.trim()) close()
    else { close(); out.push(`<p>${inline(line)}</p>`) }
  }
  close()
  return out.join('\n')
}
