import React, { useEffect, useState } from 'react'
import { api } from './lib.js'

// Small company logo beside an address on To / Cc, when the person or their email domain is a company in the list.
const cache = new Map()      // email → {id, name, logo} | null
const waiting = new Set()

export function useOrgsFor(emails) {
  const [, bump] = useState(0)
  const key = emails.map((e) => e.toLowerCase()).sort().join(',')
  useEffect(() => {
    const need = key ? key.split(',').filter((e) => !cache.has(e) && !waiting.has(e)) : []
    if (!need.length) return
    need.forEach((e) => waiting.add(e))
    let live = true
    api('/orgs-for-emails?emails=' + encodeURIComponent(need.join(',')))
      .then((r) => { need.forEach((e) => cache.set(e, r?.[e] || null)) })
      .catch(() => {})
      .finally(() => { need.forEach((e) => waiting.delete(e)); if (live) bump((n) => n + 1) })
    return () => { live = false }
  }, [key])
  return (e) => cache.get(e.toLowerCase()) || null
}

export function OrgMark({ org, size = 16 }) {
  const [bad, setBad] = useState(false)
  if (!org?.id) return null
  const st = { width: size, height: size, verticalAlign: 'middle', marginRight: 4 }
  return org.logo && !bad
    ? <img className="orglogo" style={st} src={`/api/orgs/${org.id}/logo?v=${encodeURIComponent(org.logo)}`} alt="" title={org.name} onError={() => setBad(true)} />
    : <span className="orglogo none" style={{ ...st, fontSize: size * 0.6 }} title={org.name} aria-hidden="true">{(org.name || '?')[0].toUpperCase()}</span>
}

// Background: us (internal) purple, customer green, anyone else yellow; no colour until known.
export const recipClass = (o) => (o ? 'k-' + o.kind : '')

// A list of addresses as text, each with its company logo.
export function Addrs({ emails }) {
  const orgOf = useOrgsFor(emails)
  return emails.map((e, i) => <React.Fragment key={e}>{i ? ', ' : ''}<span className={'addr ' + recipClass(orgOf(e))}><OrgMark org={orgOf(e)} />{e}</span></React.Fragment>)
}

export function LogoOf({ email }) {
  const orgOf = useOrgsFor(email ? [email] : [])
  return email ? <OrgMark org={orgOf(email)} /> : null
}
