import React, { useEffect, useState } from 'react'
import { api, md } from '../lib.js'
import { useTitle } from '../nav.jsx'
import { Loading, go } from '../App.jsx'

// HELP.md is one file: the first "# " title + text = Start here, each later "# " = a menu group, each "## " = a page.
const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
export function helpPages(text) {
  const pages = []; let group = null; let cur = null
  for (const line of (text || '').split('\n')) {
    let m
    if ((m = line.match(/^# (.*)/))) {
      if (!pages.length) { cur = { slug: 'start', title: 'Start here', group: null, body: [] }; pages.push(cur) }
      else { group = m[1].trim(); cur = null }
    } else if ((m = line.match(/^## (.*)/))) { cur = { slug: slug(m[1]), title: m[1].trim(), group, body: [] }; pages.push(cur) }
    else if (cur) cur.body.push(line)
  }
  return pages.map((p) => ({ ...p, body: p.body.join('\n').trim() }))
}

// One small line icon per menu group (unknown groups get none).
const ICON = {
  'Getting started': 'M5 12h14M13 6l6 6-6 6',
  'Daily work': 'M3 13h5l2 3h4l2-3h5M5 5h14l2 8v6H3v-6z',
  'Customers and people': 'M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2 20c0-3.5 3-6 7-6s7 2.5 7 6M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14c2.5.5 4 2.8 4 6',
  'Teach the app': 'M4 19V5a2 2 0 0 1 2-2h14v14H6a2 2 0 0 0-2 2zm0 0a2 2 0 0 0 2 2h14M9 7h6',
  'The app': 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM12 2v3M12 19v3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M2 12h3M19 12h3M4.9 19.1L7 17M17 7l2.1-2.1',
}
const Icon = ({ g, size = 16 }) => ICON[g] ? <svg className="helpicon" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={ICON[g]} /></svg> : null
const resetHints = () => { Object.keys(localStorage).filter((k) => k.startsWith('om-hint-')).forEach((k) => localStorage.removeItem(k)); alert('Hints are back on every screen.') }

export default function Help({ param }) {
  const [pages, setPages] = useState(null); const [err, setErr] = useState(null)
  useEffect(() => { api('/help').then((x) => setPages(helpPages(x.markdown))).catch(setErr) }, [])
  useTitle(pages && (param || 'start') !== 'start' ? pages.find((p) => p.slug === param)?.title : 'Help')
  if (!pages) return <Loading err={err} />
  const i = Math.max(0, pages.findIndex((p) => p.slug === (param || 'start')))
  const page = pages[i]; const prev = pages[i - 1]; const next = pages[i + 1]
  const groups = []
  pages.forEach((p) => { const g = groups.find((x) => x[0] === p.group); g ? g[1].push(p) : groups.push([p.group, [p]]) })
  const open = (p) => go('/help' + (p.slug === 'start' ? '' : '/' + p.slug))
  const start = page.slug === 'start'
  return <div className="helpwrap">
    <nav className="helpmenu" aria-label="Help pages">
      {groups.map(([g, ps]) => <div key={g || 'top'} className="helpgroup">
        {g && <div className="helpsec"><Icon g={g} size={14} />{g}</div>}
        {ps.map((p) => <button key={p.slug} className={'helpnav' + (p === page ? ' on' : '')} aria-current={p === page ? 'page' : undefined} onClick={() => open(p)}>{p.title}</button>)}
      </div>)}
    </nav>
    <div className="helpmain">
      <label className="sr" htmlFor="helppick">Help page</label>
      <select id="helppick" className="sel helppick" value={page.slug} onChange={(e) => open(pages.find((p) => p.slug === e.target.value))}>
        {groups.map(([g, ps]) => <optgroup key={g || 'top'} label={g || 'Help'}>{ps.map((p) => <option key={p.slug} value={p.slug}>{p.title}</option>)}</optgroup>)}
      </select>
      <article className="helpdoc">
        <div className="helpcrumb">
          {start ? 'Orcanos Mail' : <><Icon g={page.group} size={14} />{page.group}</>}
        </div>
        <h1 className="helptitle">{start ? 'Help' : page.title}</h1>
        <div className="md" dangerouslySetInnerHTML={{ __html: md(page.body) }} />
        {start && <>
          <div className="helpgrid">
            {groups.filter(([g]) => g).map(([g, ps]) => <div key={g} className="helpbox">
              <div className="helpboxhead"><Icon g={g} size={18} />{g}</div>
              {ps.map((p) => <button key={p.slug} className="lnk" onClick={() => open(p)}>{p.title}</button>)}</div>)}
          </div>
          <div className="meta" style={{ marginTop: 18 }}>Closed a hint by mistake? <button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={resetHints}>Show all hints again</button></div>
        </>}
      </article>
      <div className="helppager">
        {prev ? <button className="helpstep" onClick={() => open(prev)}><span>← Previous</span><b>{prev.title}</b></button> : <span />}
        {next && <button className="helpstep next" onClick={() => open(next)}><span>Next →</span><b>{next.title}</b></button>}
      </div>
    </div>
  </div>
}
