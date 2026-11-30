import React, { useEffect, useState } from 'react'
import Star from '../Star.jsx'
import { api, fmtDate } from '../lib.js'
import { useNav } from '../nav.jsx'
import { go, Hint, Loading } from '../App.jsx'

export default function Search({ q }) {
  const query = q.get('q') || ''
  const [mode, setMode] = useNav('mode', 'smart'); const [d, setD] = useState(null); const [err, setErr] = useState(null)
  useEffect(() => { if (!query) return; setD(null); api(`/search?q=${encodeURIComponent(query)}&mode=${mode}`).then(setD).catch(setErr) }, [query, mode])
  return <div className="stack">
    <h1 className="h1">Search{query ? ': ' + query : ''}</h1>
    <Hint id="search">Search every synced email. Filters: <b>from:</b>name <b>account:</b>company <b>after:</b>2026-01-01 <b>before:</b>2026-06-01. Want a written summary instead? Use <b>Learned topics</b>.</Hint>
    <div className="pills">{[['smart', 'Smart: words + meaning'], ['exact', 'Exact: every word'], ['meaning', 'By meaning']].map(([k, l]) => <button key={k} className={'pill' + (mode === k ? ' on' : '')} onClick={() => setMode(k)}>{l}</button>)}
      {query && <button className="pill" onClick={() => go('/topics?title=' + encodeURIComponent(query))}>Learn this as a topic →</button>}</div>
    {d && mode !== 'exact' && !d.semantic && <div className="meta">Search by meaning is off (Settings). Showing word matches.</div>}
    {d && d.semantic && d.index && d.index.indexed < d.index.total && <div className="meta">Still learning your mail for search by meaning: {d.index.indexed.toLocaleString()} of {d.index.total.toLocaleString()} emails. Results get better as it finishes.</div>}
    {!query ? <div className="empty">Type in the search box at the top.</div> : !d ? <Loading err={err} /> : d.results.length === 0 ? <div className="empty">No matches.</div> :
      d.results.map((r) => <div key={r.gmail_message_id} className="card">
        <button className="subj" onClick={() => go('/thread/' + r.gmail_thread_id)}><Star id={r.gmail_thread_id} />{r.subject}</button>
        <div className="meta">{r.from_name} · {r.org || '—'} · {fmtDate(r.internal_ms)}{r.match === 'meaning' && <> · <span className="tag" title="Found by meaning, not by the exact words">similar meaning</span></>}</div>
        <div className="txt" style={{ marginTop: 4, color: '#3a3550' }}>{r.snip}</div></div>)}
  </div>
}
