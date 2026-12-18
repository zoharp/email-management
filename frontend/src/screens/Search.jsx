import React, { useEffect, useState } from 'react'
import Star from '../Star.jsx'
import { TopicTags } from '../TopicTag.jsx'
import { api, fmtDate } from '../lib.js'
import { useNav } from '../nav.jsx'
import { go, Hint, Loading } from '../App.jsx'

export default function Search({ q }) {
  const query = q.get('q') || ''
  const [mode, setMode] = useNav('mode', 'smart'); const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const [sort, setSort0] = useState(() => localStorage.getItem('om-search-sort') || 'best')   // best match (AI) or newest first, kept per browser
  const setSort = (v) => { localStorage.setItem('om-search-sort', v); setSort0(v) }
  const [ask, setAsk0] = useState(() => localStorage.getItem('om-search-ask') || 'off')   // read the search as a question: off / local / ai (R238)
  const setAsk = (v) => { localStorage.setItem('om-search-ask', v); setAsk0(v) }
  useEffect(() => { if (!query) return; setD(null); setErr(null); api(`/search?q=${encodeURIComponent(query)}&mode=${mode}&sort=${sort}&ask=${ask}`).then(setD).catch(setErr) }, [query, mode, sort, ask])
  return <div className="stack">
    <h1 className="h1">Search{query ? ': ' + query : ''} <Hint id="search">Search every synced email. Small spelling mistakes are fixed from words in your own mail. Filters: <b>from:</b> / <b>to:</b> a name or address, <b>customer:</b> a company name or its domain (suggested as you type), <b>after:</b>2026-01-01 <b>before:</b>2026-06-01. <span className="hp"><b>Read as a question</b>: type it the way you would say it, e.g. <i>emails from abrams (customer) about sandbox last month</i>. <b>Local</b> finds your customers, people and dates on this computer, free. <b>AI</b> lets Claude read the question (only the question is sent), about $0.0001 a search. The cost of every search is shown under it.</span> Want a written summary instead? Use <b>Learned topics</b>.</Hint></h1>
    <div className="pills">{[['smart', 'Smart: words + meaning'], ['exact', 'Exact: every word'], ['meaning', 'By meaning']].map(([k, l]) => <button key={k} className={'pill' + (mode === k ? ' on' : '')} onClick={() => setMode(k)}>{l}</button>)}
      {query && <button className="pill" onClick={() => go('/topics?title=' + encodeURIComponent(query))}>Learn this as a topic →</button>}</div>
    <div className="pills" aria-label="Order by"><span className="meta" style={{ alignSelf: 'center' }}>Order by</span>{[['best', 'Best match'], ['date', 'Newest first']].map(([k, l]) => <button key={k} className={'pill' + (sort === k ? ' on' : '')} onClick={() => setSort(k)} title={k === 'best' ? 'Closest to your words and their meaning first' : 'The best matches, newest first'}>{l}</button>)}</div>
    <div className="pills" aria-label="Read as a question"><span className="meta" style={{ alignSelf: 'center' }}>Read as a question</span>{[['off', 'Off'], ['local', 'Local'], ['ai', 'AI']].map(([k, l]) => <button key={k} className={'pill' + (ask === k ? ' on' : '')} onClick={() => setAsk(k)} title={{ off: 'Search the words as typed', local: 'Find customers, people and dates in the question on this computer. Free.', ai: 'Claude reads the question (only the question is sent). About $0.0001.' }[k]}>{l}</button>)}</div>
    {d && <Cost c={d.cost} today={d.today} />}
    {d && d.plan && <Plan p={d.plan} />}
    {d && mode !== 'exact' && !d.semantic && <div className="meta">Search by meaning is off (Settings). Showing word matches.</div>}
    {d && d.semantic && d.index && d.index.indexed < d.index.total && <div className="meta">Still learning your mail for search by meaning: {d.index.indexed.toLocaleString()} of {d.index.total.toLocaleString()} emails. Results get better as it finishes.</div>}
    {d && d.fixed && Object.keys(d.fixed).length > 0 && <div className="meta search-fixed">Also searched for {Object.entries(d.fixed).map(([w, f], i) => <span key={w}>{i ? ', ' : ''}<b>{f}</b> <span className="muted">(you typed {w})</span></span>)}</div>}
    {!query ? <div className="empty">Type in the search box at the top.</div> : !d ? <Loading err={err} /> : d.results.length === 0 ? <div className="empty">No matches.</div> :
      d.results.map((r) => <div key={r.gmail_message_id} className="card">
        <div className="with-tags"><div className="wt-main"><button className="subj" onClick={() => go('/thread/' + r.gmail_thread_id)}><Star id={r.gmail_thread_id} toggle />{r.subject}</button></div><span className="wt-side"><TopicTags id={r.gmail_thread_id} /></span></div>
        <div className="meta">{r.from_name} · {r.org || '—'} · {fmtDate(r.internal_ms)}{r.match === 'meaning' && <> · <span className="tag" title="Found by meaning, not by the exact words">similar meaning</span></>}{r.match === 'filter' && <> · <span className="tag" title="Matches the filters; the question had no subject words">filter</span></>}</div>
        <div className="txt" style={{ marginTop: 4, color: '#3a3550' }}>{r.snip}</div></div>)}
  </div>
}

const usd = (v) => v === 0 ? 'free' : '$' + (v < 0.01 ? v.toFixed(5) : v.toFixed(4))
const MODEL = { 'claude-haiku-5-5': 'Haiku 5.5', 'claude-sonnet-5-5': 'Sonnet 5.5', 'claude-opus-5-5': 'Opus 5.5' }

// The cost of this search and of today's AI searches (R238). Local reading and the search itself run on this computer.
function Cost({ c, today }) {
  if (!c) return null
  const what = c.engine === 'ai' ? (c.reused ? <>AI reading reused (same question) · <b>free</b></>
    : <>AI ({MODEL[c.model] || c.model}) · <b>{usd(c.usd)}</b> · {c.input_tokens} in / {c.output_tokens} out tokens · {(c.ms / 1000).toFixed(1)} s</>)
    : c.engine === 'local' ? <>read locally · <b>free</b> · {c.ms} ms</> : <>words as typed · <b>free</b></>
  return <div className="meta search-cost">This search: {what}{c.note && <span className="muted"> · {c.note}</span>}
    {today && <> · Today: {today.searches} AI search{today.searches === 1 ? '' : 'es'}, {usd(today.usd)} <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => go('/usage')}>Claude usage</button></>}</div>
}

// How the question was read, as chips: a wrong reading is visible at once.
function Plan({ p }) {
  const chips = [...p.orgs.map((o) => [o.kind === 'customer' ? 'Customer' : 'Company', o.name]), ...p.people.map((x) => ['Person', x.name]),
    p.kind && ['Type', p.kind], p.dates && ['When', p.dates], !p.dates && p.after && ['From', p.after], !p.dates && p.before && ['Before', p.before],
    p.direction && ['Mail', p.direction === 'out' ? 'sent by me' : 'sent to me'], p.about && ['About', p.about],
    ...p.unknown.map((n) => ['Not in contacts (searched as a word)', n])].filter(Boolean)
  const extra = p.keywords.filter((k) => !p.about.toLowerCase().split(/\s+/).includes(k))
  return <div className="pills" aria-label="How the question was read"><span className="meta" style={{ alignSelf: 'center' }}>Understood</span>
    {chips.length ? chips.map(([k, v], i) => <span key={i} className="tag" style={{ alignSelf: 'center' }}>{k}: {v}</span>) : <span className="meta">nothing to filter on</span>}
    {extra.length > 0 && <span className="meta" style={{ alignSelf: 'center' }}>also words: {extra.join(', ')}</span>}</div>
}
