import React, { useEffect, useState } from 'react'
import { api, post, md } from '../lib.js'
import { go, Hint, Loading } from '../App.jsx'

const hrs = (h) => h == null ? '—' : h < 1 ? Math.round(h * 60) + ' min' : h < 48 ? Math.round(h) + ' h' : Math.round(h / 24) + ' days'
const pct = (x) => x == null ? '—' : x + '%'
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

// Playbook tab: what the app learned from the mail you sent — who you answer, how fast, how you write, and why.
export function ReplyStyle() {
  const [d, setD] = useState(null); const [err, setErr] = useState(null); const [busy, setBusy] = useState(false)
  useEffect(() => { api('/style').then(setD).catch(setErr) }, [])
  async function learn() {
    setBusy(true); setErr(null)
    try { setD(await post('/style/learn', {})) } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  if (!d) return <Loading err={err} />
  const f = d.facts
  const busiest = f.hours.indexOf(Math.max(...f.hours))
  return <div className="stack">
    <Hint id="pb-style">What the app learned from the mail you sent: whom you answer, how fast, how you write and why. AI drafts use the style it learned. Never changes Gmail.</Hint>
    <div className="kpis">
      <div className="kpi"><span className="kpiv">{f.replies}</span><span className="kpil">replies (of {f.sent} sent)</span></div>
      <div className="kpi"><span className="kpiv">{pct(f.rate)}</span><span className="kpil">of mail to you answered</span></div>
      <div className="kpi"><span className="kpiv">{hrs(f.median_hours)}</span><span className="kpil">typical time to reply</span></div>
      <div className="kpi"><span className="kpiv">{f.median_words ?? '—'}</span><span className="kpil">words in a typical reply</span></div>
      <div className="kpi"><span className="kpiv">{pct(f.hebrew_share)}</span><span className="kpil">replies in Hebrew</span></div>
      <div className="kpi"><span className="kpiv">{f.replies ? busiest + ':00' : '—'}</span><span className="kpil">busiest reply hour</span></div>
    </div>
    <div className="meta">From {f.since || '—'} to {f.until || '—'} · counted {d.facts_at?.slice(0, 16).replace('T', ' ')} · greeting: {f.greetings.map((g) => `"${g.text}" ${g.share}%`).join(', ') || '—'} · sign-off: {f.signoffs.map((g) => `"${g.text}" ${g.share}%`).join(', ') || '—'}</div>

    <div className="card stack">
      <div className="between"><b>Learned style</b>
        <button className="btn" disabled={busy || !f.replies} onClick={learn} title="Sends up to 60 of your replies, each with the email it answers, to Claude">{busy ? 'Reading your replies…' : d.learned_at ? 'Learn again' : 'Learn my style'}</button></div>
      {err && <div className="err">{String(err.message || err)}</div>}
      {!d.learned_at ? <div className="empty">Not learned yet. <b>Learn my style</b> sends a sample of your replies to Claude and saves what it finds as <b>How I write</b> lessons.</div>
        : <div className="meta">Learned {d.learned_at.slice(0, 10)} · {d.engine === 'facts' ? 'from the counts only (no AI key)' : `${d.engine}, from ${d.sample_count} replies`} · edit or delete the lessons in <button className="lnk" style={{ padding: 0, minHeight: 0, fontSize: 12 }} onClick={() => go('/playbook?tab=taught')}>Taught the AI</button></div>}
      {d.lessons.map((t) => <div key={t.key}><b>{t.term.replace('Learned: ', '')}</b><div className="md" dangerouslySetInnerHTML={{ __html: md(t.body_md) }} /></div>)}
      {d.ai && <><div><b>When I reply</b><div className="md" dangerouslySetInnerHTML={{ __html: md(d.ai.when_i_reply) }} /></div>
        <div><b>When I don't</b><div className="md" dangerouslySetInnerHTML={{ __html: md(d.ai.when_i_dont) }} /></div>
        {d.ai.phrases?.length > 0 && <div className="meta">Phrases you use: {d.ai.phrases.map((p) => `"${p}"`).join(' · ')}</div>}</>}
    </div>

    <b>By audience</b>
    <div className="tblwrap"><table className="tbl"><thead><tr><th>Audience</th><th>People</th><th>Mail to you</th><th>Answered</th><th>Time to reply</th><th>Words</th></tr></thead><tbody>
      {f.audiences.map((a) => <tr key={a.category}><td>{a.label}</td><td>{a.people}</td><td>{a.incoming}</td><td>{pct(a.rate)}</td><td>{hrs(a.median_hours)}</td><td>{a.median_words ?? '—'}</td></tr>)}
    </tbody></table></div>

    <b>Why you answer</b>
    <div className="tblwrap"><table className="tbl"><thead><tr><th>Mail that…</th><th>Count</th><th>You answered</th></tr></thead><tbody>
      {f.signals.map((s) => <tr key={s.label}><td>{s.label}</td><td>{s.incoming}</td><td>{pct(s.rate)}</td></tr>)}
    </tbody></table></div>

    <b>Whom you answer most</b>
    <People rows={f.top_people} />
    {f.rarely_answer.length > 0 && <><b>Write to you, rarely answered</b><People rows={f.rarely_answer} /></>}

    <div className="meta">Replies by day: {DAYS.map((x, i) => `${x} ${f.weekdays[i]}`).join(' · ')} · reply-all {pct(f.reply_all_share)}</div>
  </div>
}

function People({ rows }) {
  return <div className="tblwrap"><table className="tbl"><thead><tr><th>Person</th><th>Audience</th><th>Mail to you</th><th>Answered</th><th>Time to reply</th></tr></thead><tbody>
    {rows.map((p) => <tr key={p.id}><td><button className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => go('/person/' + p.id)}>{p.name}</button>{p.org && <span className="meta"> · {p.org}</span>}</td>
      <td>{p.category}</td><td>{p.incoming}</td><td>{pct(p.rate)}</td><td>{hrs(p.median_hours)}</td></tr>)}
  </tbody></table></div>
}
