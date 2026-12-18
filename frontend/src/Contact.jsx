import React from 'react'

// Phone numbers and street addresses in any text (summaries, key facts, Review cards, contact rows, R202):
// coloured, with a small icon; a phone opens the dialler, an address gets a map icon that opens Google Maps.

// +1 973 256 1200 · +972-54-1234567 · (973) 256-1200 · 973-256-1200 · 973.256.1200 · 03-1234567
export const PHONE = '(?<![\\p{L}\\d+])(?:\\+\\d{1,3}[\\s.-]?(?:\\(\\d{1,4}\\)[\\s.-]?)?\\d{1,4}[\\s.-]?\\d{3,4}[\\s.-]?\\d{3,4}|\\(\\d{3}\\)\\s?\\d{3}[.-]\\d{4}|\\d{3}[.-]\\d{3}[.-]\\d{4}|0\\d{1,2}-\\d{7})(?![\\p{L}\\d])'

const SUFFIX = '(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way|Court|Ct|Place|Pl|Parkway|Pkwy|Plaza|Square|Sq|Terrace|Ter|Circle|Cir|Highway|Hwy|Turnpike|Tpke)\\.?'
const UNIT = '(?:,?\\s(?:Suite|Ste|Unit|Floor|Fl|Building|Bldg|#)\\.?\\s?[\\w-]+)?'
const CITY = '(?:,\\s\\p{Lu}[\\p{L}.\'-]*(?:\\s\\p{Lu}[\\p{L}.\'-]*){0,3},\\s[A-Z]{2}(?:\\s\\d{5}(?:-\\d{4})?)?)?'
// 440 Route 46, Totowa, NJ 07512 · 12 Main Street, Suite 4 · 1 Market St, San Francisco, CA 94105 · or Totowa, NJ 07512 alone
export const ADDRESS = `(?<![\\p{L}\\d])(?:\\d{1,6}[A-Z]?\\s(?:(?:[\\p{Lu}\\d][\\p{L}\\d.'-]*\\s){1,4}${SUFFIX}|(?:Route|Rte|Highway|Hwy|US|State\\sRoute|County\\sRoad)\\s\\d{1,4})${UNIT}${CITY}|\\p{Lu}\\p{Ll}+(?:\\s\\p{Lu}\\p{Ll}+){0,2},\\s[A-Z]{2}\\s\\d{5}(?:-\\d{4})?)(?![\\p{L}\\d])`

export const telHref = (n) => 'tel:' + String(n).replace(/[^\d+]/g, '')
export const mapHref = (a) => 'https://www.google.com/maps/search/?api=1&query=' + encodeURIComponent(a)

const Ico = ({ d }) => <svg className="ci-ico" viewBox="0 0 24 24" width="12" height="12" aria-hidden="true" fill="none"
  stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d={d} /></svg>
const PHONE_D = 'M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z'
const PIN_D = 'M12 22s7-6.2 7-12a7 7 0 0 0-14 0c0 5.8 7 12 7 12zM12 12.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z'
const MAP_D = 'M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2zM9 4v14M15 6v14'

export function Phone({ number }) {
  return <a className="ci-phone" href={telHref(number)} title={'Call ' + number}><Ico d={PHONE_D} />{number}</a>
}

export function Address({ text }) {
  return <span className="ci-addr"><Ico d={PIN_D} />{text}<a className="ci-map" href={mapHref(text)} target="_blank" rel="noopener noreferrer"
    title="Open in Google Maps" aria-label={'Open ' + text + ' in Google Maps'}><Ico d={MAP_D} /></a></span>
}

// Plain text with only phones and addresses marked (contact rows, signature address)
const RE = new RegExp(`(?<p>${PHONE})|(?<ad>${ADDRESS})`, 'gu')
export function ContactText({ text, render = (s) => s }) {
  const s = text == null ? '' : String(text)
  const out = []; let last = 0; let m
  RE.lastIndex = 0
  while ((m = RE.exec(s))) {
    if (!m[0]) { RE.lastIndex++; continue }
    if (m.index > last) out.push(render(s.slice(last, m.index), 't' + last))
    out.push(m.groups.p ? <Phone key={m.index} number={m[0]} /> : <Address key={m.index} text={m[0]} />)
    last = m.index + m[0].length
  }
  if (last < s.length) out.push(render(s.slice(last), 't' + last))
  return <>{out}</>
}
