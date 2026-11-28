import React, { useEffect, useState } from 'react'
import { api, hours, fmtDate } from '../lib.js'
import { go, Hint, Loading } from '../App.jsx'

const TABS = [['overlooked', 'Overlooked'], ['waiting', 'Waiting on them'], ['long', 'Long or split'], ['people', 'People'], ['me', 'You'], ['noise', 'Noise']]

export default function Insights({ q }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null)
  const [tab, setTab] = useState(q.get('tab') || 'overlooked')
  useEffect(() => { api('/insights').then(setD).catch(setErr) }, [])
  if (!d) return <Loading err={err} />
  const T = (n) => ({ overlooked: d.overlooked.length, waiting: d.waiting_on_them.length, long: d.long_threads.length + d.fragmented.length, people: d.people.length })[n]
  return <div className="stack">
    <div><h1 className="h1">Insights · {d.window[0].slice(0, 4)}</h1><div className="meta">{d.threads_analyzed} real conversations. Junk and repeats are left out.</div></div>
    <div className="pills" role="tablist">{TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={'pill' + (tab === k ? ' on' : '')} onClick={() => setTab(k)}>{l}{T(k) != null ? ' · ' + T(k) : ''}</button>)}</div>

    {tab === 'overlooked' && <>
      <Hint id="ins-over">Requests from outside that <b>nobody on our side answered</b>, worst first: customers, VIPs, urgent words, repeated pings, age.</Hint>
      {d.overlooked.length === 0 ? <div className="empty">Nothing overlooked. Well done.</div> : d.overlooked.map((o) => <div key={o.thread} className="card">
        <div className="between" style={{ alignItems: 'center' }}><button className="subj" onClick={() => go('/thread/' + o.thread)}>{o.subject}</button>
          <span className="row">{o.vip && <span className="tag warn">VIP</span>}<span className="tag">{o.waiting_days} days</span></span></div>
        <div className="meta">{o.from} · {o.org || '—'} ({o.kind}) · {o.pings > 1 ? o.pings + ' pings · ' : ''}{o.state}</div>
        <div className="txt" style={{ marginTop: 6 }}>“{o.ask}”</div>
        {o.signals.length > 0 && <div className="row" style={{ marginTop: 6 }}>{o.signals.map((s) => <span key={s} className="tag warn">{s}</span>)}</div>}
      </div>)}
    </>}

    {tab === 'waiting' && <>
      <Hint id="ins-wait">Emails <b>you</b> sent with a question or request that got no answer. Nudge, call, or close them.</Hint>
      {d.waiting_on_them.length === 0 ? <div className="empty">Nobody owes you an answer.</div> : d.waiting_on_them.map((w) => <div key={w.thread} className="card">
        <div className="between" style={{ alignItems: 'center' }}><button className="subj" onClick={() => go('/thread/' + w.thread)}>{w.subject}</button><span className="tag">{w.waiting_days} days</span></div>
        <div className="meta">To {w.to} · {w.org || '—'}{w.my_emails_in_a_row > 1 ? ` · you wrote ${w.my_emails_in_a_row} times in a row` : ''}</div>
        <div className="txt" style={{ marginTop: 6 }}>“{w.ask}”</div></div>)}
    </>}

    {tab === 'long' && <>
      <Hint id="ins-long">Conversations with <b>too many messages</b> (15+ or 10+ back-and-forths), and topics <b>split across several threads</b>. A call or one summary email usually ends them.</Hint>
      {d.long_threads.map((t) => <div key={t.thread} className="card"><button className="subj" onClick={() => go('/thread/' + t.thread)}>{t.subject}</button>
        <div className="meta">{t.org || '—'} · {t.messages} messages · {t.turns} turns · {t.days} days</div><div className="meta">{t.hint}</div></div>)}
      {d.fragmented.map((f, n) => <div key={n} className="card"><b>{f.subject}</b><div className="meta">{f.org} · split across {f.threads} threads</div><div className="meta">{f.hint}</div></div>)}
      {d.long_threads.length + d.fragmented.length === 0 && <div className="empty">No overly long or split conversations.</div>}
    </>}

    {tab === 'people' && <>
      <Hint id="ins-people">How each person works with you: <b>their reply time</b>, <b>yours</b>, how often you must follow up, and when they are active.</Hint>
      <div className="tblwrap"><table className="tbl"><thead><tr><th>Person</th><th>Their reply</th><th>Your reply</th><th>Answers</th><th>Follow-ups</th><th>Tips</th></tr></thead><tbody>
        {d.people.map((p) => <tr key={p.id}><td><b style={{ fontWeight: 600 }}>{p.name}</b><div className="meta">{p.org || p.email} · {p.from_them}↓ {p.to_them}↑</div></td>
          <td>{hours(p.their_median_reply_h)}</td><td>{hours(p.my_median_reply_h)}</td><td>{p.answer_rate == null ? '—' : Math.round(p.answer_rate * 100) + '%'}</td>
          <td>{p.avg_follow_ups || 0}</td><td className="meta" style={{ minWidth: 220 }}>{p.tips.join(' ')}</td></tr>)}
      </tbody></table></div>
    </>}

    {tab === 'me' && <>
      <Hint id="ins-me">Your own habits from the mail you sent. Use the tips to answer faster and write clearer.</Hint>
      <div className="tiles">
        <Tile n={d.me.sent} l="Emails you sent" /><Tile n={hours(d.me.median_reply_h)} l="Your median reply" />
        <Tile n={(d.me.same_day_pct ?? '—') + '%'} l="Answered same day" /><Tile n={d.me.after_hours_pct + '%'} l="Before 7:00 or after 21:00" />
        <Tile n={d.me.weekend_pct + '%'} l="On weekends" /><Tile n={d.me.avg_words} l="Average words" />
      </div>
      <div className="card"><p className="cap">Tips for you</p>{d.me.tips.length ? <ul>{d.me.tips.map((t) => <li key={t} className="txt">{t}</li>)}</ul> : <div className="empty">No issues found.</div>}</div>
      <div className="card"><p className="cap">Reply speed by kind of contact</p>{Object.entries(d.me.median_reply_h_by_kind).map(([k, v]) => <div key={k} className="item"><span>{k}</span><span>{hours(v)}</span></div>)}</div>
      {d.me.chasing.length > 0 && <div className="card"><p className="cap">Where you chased (3+ emails in a row)</p>{d.me.chasing.map((c) => <div key={c.thread} className="item"><button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/thread/' + c.thread)}>{c.subject}</button><span className="meta">{c.follow_ups} follow-ups{c.still_waiting ? ' · still waiting' : ''}</span></div>)}</div>}
    </>}

    {tab === 'noise' && <>
      <Hint id="ins-noise">What the scan <b>left out</b>. If something here matters, add a <b>keep</b> rule in the Playbook.</Hint>
      <div className="tiles">{Object.entries(d.excluded).map(([k, v]) => <Tile key={k} n={v} l={{ promo: 'Promotions', bulk: 'Mailing lists', auto: 'Automatic', repeat_older: 'Older repeats', rule_junk: 'Your junk rules' }[k] || k} />)}</div>
      <div className="card"><p className="cap">Noisiest senders</p>{d.noisiest_senders.map((s) => <div key={s.sender} className="item"><span style={{ wordBreak: 'break-all' }}>{s.sender}</span><span className="meta">{s.threads} · {s.reason}</span></div>)}
        <button className="lnk" onClick={() => go('/playbook')}>Manage sender rules</button></div>
    </>}
  </div>
}

const Tile = ({ n, l }) => <div className="tile" style={{ cursor: 'default' }}><span className="num">{n}</span><span className="meta">{l}</span></div>
