import React from 'react'

// Plain text with every http(s) address turned into a link that opens in a new tab (R149). Text only — never HTML.
const URL_RE = /https?:\/\/[^\s<>"']+/g
const TRAIL = /[.,;:!?)\]}'"]+$/   // sentence punctuation after an address is not part of it

export default function Linked({ text }) {
  const s = text == null ? '' : String(text)
  const out = []; let last = 0; let m
  URL_RE.lastIndex = 0
  while ((m = URL_RE.exec(s))) {
    let url = m[0]
    const tail = (url.match(TRAIL) || [''])[0]
    if (tail && !(tail.startsWith(')') && url.includes('('))) url = url.slice(0, url.length - tail.length)
    if (m.index > last) out.push(s.slice(last, m.index))
    out.push(<a key={m.index} href={url} target="_blank" rel="noopener noreferrer" style={{ wordBreak: 'break-all' }}>{url}</a>)
    last = m.index + url.length
  }
  if (last < s.length) out.push(s.slice(last))
  return <>{out}</>
}
