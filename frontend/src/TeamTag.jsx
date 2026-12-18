import React from 'react'

// A team address (support@, sales@, marketing@ …) gets a small tag after the name (R243), so a shared address is not
// taken for one person. Read from the address only; nothing is stored.
const TEAM = {
  support: 'Support', help: 'Support', helpdesk: 'Support', service: 'Support', customerservice: 'Support', care: 'Support',
  sales: 'Sales', marketing: 'Marketing', billing: 'Billing', invoices: 'Billing', payments: 'Billing', accounts: 'Billing',
  info: 'Info', hello: 'Info', contact: 'Info', team: 'Team', hr: 'HR', jobs: 'HR', careers: 'HR',
  noreply: 'No reply', 'no-reply': 'No reply', donotreply: 'No reply',
}
export const teamOf = (email) => TEAM[(email || '').toLowerCase().split('@')[0]] || null

export function TeamTag({ email }) {
  const t = teamOf(email)
  return t ? <span className="team-tag" title="A shared team address, not one person">{t}</span> : null
}
