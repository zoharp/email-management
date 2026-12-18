import React, { useMemo, useState } from 'react'

// Topic icons (R143): an emoji per topic, picked from this list. Each has the words it is found by, so the search box
// and the suggestions from the topic's name use the same list. Plain words only; no AI.
export const ICONS = [
  ['🛒', 'purchase buy buying shop shopping order cart store amazon'], ['📦', 'package delivery shipment shipping parcel box courier dhl fedex ups'],
  ['🧾', 'receipt invoice bill billing expense expenses'], ['💳', 'card credit payment pay charge subscription'],
  ['💰', 'money funding fund investment invest investor raise revenue'], ['💵', 'cash dollar price pricing cost budget'],
  ['🏦', 'bank banking loan mortgage account finance'], ['📈', 'growth sales forecast stock market kpi metrics'],
  ['📊', 'report reporting dashboard analytics data statistics'], ['🤝', 'deal partner partnership agreement business opportunity collaboration'],
  ['💼', 'business work job career office company corporate'], ['🏢', 'company corporate building office headquarters customer'],
  ['👤', 'person contact customer client user'], ['👥', 'team people group staff hr hiring colleagues'],
  ['🧑‍💼', 'recruiting candidate hire hiring interview employee consultant'], ['🎯', 'lead prospect target goal opportunity campaign'],
  ['📣', 'marketing campaign announcement launch pr press'], ['📰', 'news newsletter press article media'],
  ['📝', 'contract document draft notes proposal agreement signature'], ['📄', 'document file paper pdf form'],
  ['⚖️', 'legal law lawyer court attorney compliance dispute'], ['🛡️', 'security insurance protection risk safety'],
  ['🔒', 'privacy password access security gdpr'], ['✅', 'approval approve done task todo checklist validation verification'],
  ['📋', 'audit checklist quality qms iso fda regulatory submission'], ['🧪', 'test testing lab clinical trial research experiment'],
  ['🏥', 'hospital medical health clinic healthcare patient doctor'], ['💊', 'pharma medicine drug pharmacy prescription'],
  ['🩺', 'doctor medical device checkup health'], ['🧬', 'biotech dna genetics science'],
  ['💻', 'software computer laptop it tech development code saas'], ['🖥️', 'server hosting cloud infrastructure it'],
  ['☁️', 'cloud aws azure google hosting'], ['🐞', 'bug defect issue error problem support ticket'],
  ['🛠️', 'support maintenance repair fix tools service'], ['⚙️', 'settings configuration integration engineering setup'],
  ['🔌', 'integration api connector plugin'], ['🤖', 'ai artificial intelligence bot automation claude gpt'],
  ['📱', 'phone mobile app iphone android'], ['🌐', 'website web domain internet online'],
  ['✉️', 'email mail letter message'], ['📞', 'call phone meeting conference'],
  ['📅', 'meeting calendar schedule appointment event date'], ['⏰', 'deadline reminder due urgent time'],
  ['🎓', 'education school university course training learning student'], ['📚', 'books study learning knowledge library'],
  ['🎤', 'conference talk webinar speaker presentation event'], ['🎉', 'party celebration event birthday holiday'],
  ['✈️', 'travel trip flight airline vacation abroad visa'], ['🏨', 'hotel booking stay accommodation'],
  ['🚗', 'car vehicle lease rental insurance garage'], ['🚚', 'shipping logistics freight transport delivery'],
  ['🏠', 'home house rent apartment real estate property'], ['🔑', 'keys rent lease landlord property'],
  ['🛂', 'visa immigration passport green card citizenship i-140 uscis'], ['🌍', 'international global country abroad embassy'],
  ['🇺🇸', 'usa america us united states'], ['🇮🇱', 'israel israeli'],
  ['👨‍👩‍👧', 'family kids children parents personal'], ['❤️', 'personal love friends health'],
  ['🏋️', 'gym fitness sport sports training health'], ['🍽️', 'food restaurant dinner lunch catering'],
  ['🎁', 'gift present donation charity'], ['🏛️', 'government tax authority official ministry'],
  ['🧮', 'tax accounting accountant bookkeeping vat audit'], ['📑', 'tender rfp rfq quote quotation bid'],
  ['🏷️', 'price pricing discount offer promotion coupon'], ['🔁', 'renewal subscription recurring renew'],
  ['🚀', 'launch startup release product new'], ['🧩', 'product feature module solution'],
  ['🗂️', 'project projects folder archive files'], ['🏗️', 'construction build building renovation'],
  ['🎨', 'design creative brand branding logo art'], ['📷', 'photo photos camera video media'],
  ['🎬', 'video movie film production'], ['🎵', 'music audio podcast'],
  ['🌱', 'new early seed growth sustainability green'], ['🔥', 'urgent hot important critical escalation'],
  ['⭐', 'vip important favorite key'], ['💡', 'idea ideas innovation brainstorm'],
  ['❓', 'question questions help inquiry'], ['📌', 'pinned important note'],
  ['🗳️', 'board vote shareholders election'], ['🧑‍⚖️', 'judge arbitration court mediation'],
  ['🏆', 'award win competition prize'], ['🎟️', 'ticket tickets event concert show'],
  ['🐶', 'dog pet pets vet'], ['⚽', 'football soccer sport game'],
]

const words = (s) => (s || '').toLowerCase().split(/[^a-z0-9֐-׿-]+/).filter((w) => w.length > 1)

// Icons whose words start with a word of the name (or the other way round), best first.
export function suggestIcons(name, n = 6) {
  const ws = words(name)
  if (!ws.length) return []
  const scored = ICONS.map(([e, k], i) => {
    const ks = k.split(' '); let s = 0
    for (const w of ws) for (const x of ks) { if (x === w) s += 3; else if (w.length > 2 && (x.startsWith(w) || w.startsWith(x))) s += 1 }
    return { e, s, i }
  }).filter((x) => x.s > 0)
  return scored.sort((a, b) => b.s - a.s || a.i - b.i).slice(0, n).map((x) => x.e)
}

// The picker: suggestions from the name, a search box, the full list, and No icon.
// `value` = the chosen emoji ('' = none); `name` = the topic name the suggestions follow.
export function IconPicker({ value, onChange, name }) {
  const [q, setQ] = useState(''); const [open, setOpen] = useState(false)
  const sug = useMemo(() => suggestIcons(name), [name])
  const found = useMemo(() => { const ws = words(q); return ws.length ? ICONS.filter(([, k]) => ws.every((w) => k.split(' ').some((x) => x.startsWith(w)))) : ICONS }, [q])
  const btn = (e, label, close) => <button key={e} type="button" className={'icon-pick' + (value === e ? ' on' : '')} title={label} aria-label={label} aria-pressed={value === e} onClick={() => { onChange(e); if (close) { setOpen(false); setQ('') } }}>{e}</button>
  const label = (e) => (ICONS.find((x) => x[0] === e)?.[1].split(' ')[0]) || e
  return <div className="stack" style={{ gap: 6 }}>
    <div className="row" style={{ flexWrap: 'wrap', gap: 4 }}>
      {sug.length > 0 ? <span className="meta" style={{ marginRight: 4 }}>Suggested:</span> : <span className="meta" style={{ marginRight: 4 }}>{value ? 'Icon:' : 'No suggestion for this name.'}</span>}
      {sug.map((e) => btn(e, label(e)))}
      {value && !sug.includes(value) && btn(value, label(value))}
      <button type="button" className={'icon-pick none' + (!value ? ' on' : '')} aria-pressed={!value} onClick={() => onChange('')}>No icon</button>
      <button type="button" className="lnk" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Close list' : 'More icons…'}</button>
    </div>
    {open && <div className="stack" style={{ gap: 6 }}>
      <input className="inp" aria-label="Search icons" placeholder="Search icons, e.g. travel, legal, money" value={q} autoFocus onChange={(e) => setQ(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Escape') { e.stopPropagation(); setOpen(false) } if (e.key === 'Enter') { e.preventDefault(); if (found[0]) { onChange(found[0][0]); setOpen(false) } } }} />
      <div className="icon-grid">{found.length ? found.map(([e, k]) => btn(e, k.split(' ').slice(0, 3).join(', '), true)) : <span className="meta">No icon for “{q}”.</span>}</div>
    </div>}
  </div>
}
