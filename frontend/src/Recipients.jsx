import React from 'react'
import { TeamTag } from './TeamTag.jsx'

// To and Cc of an email, under the From line (R240). Your own address is highlighted, so you see at once
// whether the email was written to you (To) or only copied to you (Cc). Long lists show the first few and "+N more".
const MAX = 4

function Who({ p }) {
  const label = p.me ? 'You' : (p.name || p.email)
  const tip = p.name ? p.name + ' <' + p.email + '>' : p.email
  return <><span className={p.me ? 'rcpt-me' : undefined} title={tip}>{label}</span><TeamTag email={p.email} /></>
}

function Line({ head, list }) {
  if (!list?.length) return null
  // Me first, so the highlight is never hidden behind "+N more"
  const sorted = [...list.filter((p) => p.me), ...list.filter((p) => !p.me)]
  const shown = sorted.slice(0, MAX), rest = sorted.slice(MAX)
  return <span className="rcpt-line">{head}: {shown.map((p, k) => <React.Fragment key={p.email}>{k ? ', ' : ''}<Who p={p} /></React.Fragment>)}
    {rest.length > 0 && <span className="rcpt-more" title={rest.map((p) => p.name ? p.name + ' <' + p.email + '>' : p.email).join('\n')}> +{rest.length} more</span>}</span>
}

export default function Recipients({ r }) {
  if (!r || (!r.to?.length && !r.cc?.length)) return null
  return <span className="meta rcpt" style={{ overflowWrap: 'anywhere' }}><Line head="To" list={r.to} />{r.to?.length > 0 && r.cc?.length > 0 && ' · '}<Line head="Cc" list={r.cc} /></span>
}
