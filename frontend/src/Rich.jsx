import React, { useState } from 'react'
import { AMT } from './ChargeTag.jsx'
import { PHONE, ADDRESS, Phone, Address } from './Contact.jsx'
import { MON, DATE, MONTH } from './dates.js'

// Summary text (customer summary, conversation summary, R174; key facts, R197): dates as a date label, money
// highlighted as on Review cards, standards / regulations / submissions marked, names highlighted, web addresses as links,
// phone numbers and street addresses with an icon (address → Google Maps, R202). Text only — never HTML.
const URL = 'https?:\\/\\/[^\\s<>"\']+'
// Standards, regulations and submissions (R197): ISO 13485, IEC 62304, 510(k), 21 CFR Part 11, MDR, CE mark, Stage 1 audit…
const REG = '(?<![\\p{L}\\d])(?:(?:ISO|IEC|ISO\\/IEC|EN|IEC\\/EN)\\s?\\d{4,5}(?:-\\d{1,2})?(?::\\d{4})?|510\\s?\\(k\\)|510k|21\\s?CFR(?:\\s?Part)?\\s?\\d+|(?:EU\\s)?MDR|IVDR|MDSAP|PMA|De\\sNovo|CE[\\s-]?mark(?:ing|ed)?|FDA|HIPAA|GDPR|SOC\\s?2|Part\\s11|ISO\\sStage\\s[12]\\saudit|Stage\\s[12]\\saudit|(?:[Pp]re-?)?[Ss]ubmissions?|[Cc]learance|[Cc]ertification|[Nn]otified\\sbody)(?![\\p{L}\\d])'
// Versions and custom field codes (R210), marked grey: "Version 0.6.11.494", "v2.3.1", "0.6.11" (3+ parts), "CS444"
const VER = String.raw`(?<![\p{L}\d.])(?:(?:[Vv]ersion|[Vv]er\.?|[Bb]uild|[Rr]elease)\s?v?\d+(?:\.\d+)+|v\d+(?:\.\d+){1,3}|\d+\.\d+\.\d+(?:\.\d+)?|CS\d{2,6})(?![\p{L}\d]|\.\d)`
const TRAIL = /[.,;:!?)\]}'"]+$/
const NOT_NAMES = new Set(['The', 'This', 'For', 'And', 'Team', 'Support', 'Info', 'Sales', 'Orcanos', 'Dev', 'All', 'None', 'Not', 'You'])
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

// Full names and first names ("Rakesh Singh" → also "Rakesh"); words that are not names are left out
export function nameList(names) {
  const out = new Set()
  for (const raw of names || []) {
    const n = String(raw || '').replace(/\s*[(<:].*$/, '').replace(/["']/g, '').trim()
    if (!n || n.includes('@') || n.length > 40) continue
    const first = n.split(/\s+/)[0]
    if (!NOT_NAMES.has(n)) out.add(n)
    if (first.length >= 3 && /^\p{Lu}/u.test(first) && !NOT_NAMES.has(first) && !new RegExp('^' + MON + '$').test(first)) out.add(first)
  }
  return [...out].sort((a, b) => b.length - a.length)
}

// The owner after the last " - " of an open item ("… - Amita", "… - dev team / Nikunj")
export function owners(items) {
  const out = []
  for (const x of items || []) {
    const m = String(x).match(/\s[-–—]\s([^-–—]{2,40})$/)
    if (m) out.push(...m[1].split(/\s*(?:\/|,|&|\band\b)\s*/).filter((w) => /^\p{Lu}/u.test(w)))
  }
  return out
}

function build(names) {
  const nm = names?.length ? `|(?<n>(?<![\\p{L}])(?:${names.map(esc).join('|')})(?![\\p{L}]))` : ''
  return new RegExp(`(?<u>${URL})|(?<v>${VER})|(?<p>${PHONE})|(?<ad>${ADDRESS})|(?<a>${AMT.source})|(?<d>${DATE})|(?<r>${REG})|(?<m>${MONTH})${nm}`, 'gu')
}

// Every mark Rich makes, in the order it looks for them: shown on Playbook → Text marks (R210). Add a row with a new mark.
export const MARKS = [
  ['Web links', 'Web addresses, opened in a new tab.', 'Dashboard: https://example.com/login'],
  ['Versions and custom fields', 'Version numbers (Version 0.6.11.494, v2.3.1, 0.6.11) and custom field codes (CS444): grey.', 'Fixed in Version 0.6.11.494, field CS444 and CS1207 added'],
  ['Phone numbers', 'Phone numbers with a phone icon: click to call.', 'Call +1 617-555-0134'],
  ['Street addresses', 'Street addresses with a pin; the map icon opens Google Maps.', 'Office at 200 Main Street, Boston, MA 02110'],
  ['Money', 'Amounts with a currency, K / M written in full, per month / year.', 'Licence 19,000 EUR/yr, setup $4,500 one-time'],
  ['Dates', 'The whole date: weekday, day range, year and time; a month alone; Q1–Q4.', 'Audit on Jan 19-20, 2027 at 10:00, renewal in March, go-live Q2 2027'],
  ['Standards and regulations', 'ISO / IEC standards, 510(k), 21 CFR Part 11, MDR, CE mark, FDA, submissions, audits.', 'ISO 13485 Stage 2 audit, then the 510(k) submission'],
  ['Names', 'People on the conversation, and the owner after the last “ - ” of an open item.', 'Send the quote - Rakesh'],
]

export function Rich({ text, names }) {
  const s = text == null ? '' : String(text)
  const re = build(names)
  const out = []; let last = 0; let m
  while ((m = re.exec(s))) {
    let t = m[0]
    if (!t) { re.lastIndex++; continue }
    const g = m.groups
    if (g.u) {
      const tail = (t.match(TRAIL) || [''])[0]
      if (tail && !(tail.startsWith(')') && t.includes('('))) t = t.slice(0, t.length - tail.length)
      re.lastIndex = m.index + t.length
    }
    if (m.index > last) out.push(s.slice(last, m.index))
    const k = m.index
    out.push(g.u ? <a key={k} href={t} target="_blank" rel="noopener noreferrer" style={{ wordBreak: 'break-all' }}>{t}</a>
      : g.v ? <span key={k} className="ver">{t}</span>
      : g.p ? <Phone key={k} number={t} />
      : g.ad ? <Address key={k} text={t} />
      : g.a ? <b key={k} className="amt">{t}</b>
      : g.d || g.m ? <span key={k} className="dchip">{t}</span>
      : g.r ? <span key={k} className="reg">{t}</span>
      : <span key={k} className="who">{t}</span>)
    last = m.index + t.length
  }
  if (last < s.length) out.push(s.slice(last))
  return <>{out}</>
}

// Open items with ✕ on each line: click strikes the line out (kept in this browser), click again brings it back
const doneKey = (scope) => 'om-done-' + scope
const loadDone = (scope) => { try { return new Set(JSON.parse(localStorage.getItem(doneKey(scope)) || '[]')) } catch { return new Set() } }

export function OpenItems({ items, scope, names, title = 'Open items' }) {
  const [done, setDone] = useState(() => loadDone(scope))
  if (!items?.length) return null
  const flip = (x) => {
    const d = new Set(loadDone(scope)); d.has(x) ? d.delete(x) : d.add(x)
    const keep = [...d].filter((v) => items.includes(v))          // forget lines the summary no longer has
    try { localStorage.setItem(doneKey(scope), JSON.stringify(keep)) } catch { /* private mode */ }
    setDone(new Set(keep))
  }
  return <div><b>{title}</b><ul className="openitems">{items.map((x, i) => {
    const off = done.has(x)
    return <li key={i} className={off ? 'oi-done' : ''}><span className="oi-text"><Rich text={x} names={names} /></span>
      <button className="oi-x" aria-label={off ? 'Not done' : 'Done: strike out'} title={off ? 'Bring back' : 'Done: strike it out'}
        onClick={() => flip(x)}>{off ? '↺' : '✕'}</button></li>
  })}</ul></div>
}
