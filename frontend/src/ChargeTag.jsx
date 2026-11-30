import React from 'react'

// 💳 $4.99 · 4400 — a charge (or ↩ refund) found in the email: amount, card brand, last 4 digits
const money = (c) => { try { return new Intl.NumberFormat('en-US', { style: 'currency', currency: c.currency }).format(c.amount) } catch { return c.currency + ' ' + c.amount } }
export function ChargeTag({ c }) {
  const card = c.card_last4 ? (c.card_brand ? c.card_brand + ' ' : '') + '…' + c.card_last4 : ''
  return <span className="tag charge" title={(c.kind === 'refund' ? 'Refund' : 'Charge') + ' found in the email' + (c.note ? ': ' + c.note : '')}>
    {c.kind === 'refund' ? '↩' : '💳'} {money(c)}{c.kind === 'refund' ? ' refund' : ''}{card ? ' · ' + card : ''}</span>
}
