import { ContactText } from './Contact.jsx'
import { DATE, MONTH } from './dates.js'
import React from 'react'

// 💳 $4.99 · 4400 — a charge (or ↩ refund) found in the email: amount, card brand, last 4 digits
const money = (c) => { try { return new Intl.NumberFormat('en-US', { style: 'currency', currency: c.currency }).format(c.amount) } catch { return c.currency + ' ' + c.amount } }
export function ChargeTag({ c }) {
  const card = c.card_last4 ? (c.card_brand ? c.card_brand + ' ' : '') + '…' + c.card_last4 : ''
  return <span className="tag charge" title={(c.kind === 'refund' ? 'Refund' : 'Charge') + ' found in the email' + (c.note ? ': ' + c.note : '')}>
    {c.kind === 'refund' ? '↩' : '💳'} {money(c)}{c.kind === 'refund' ? ' refund' : ''}{card ? ' · ' + card : ''}</span>
}

// Text with money amounts ($119.27, €12.50, 4.99 USD, ₪120) highlighted (R161); with K / M and the period
// ("19K EUR/yr", "€25 /month", "15K one-time", R208). One capture group only: `split(AMT)` relies on it.
const NUM = String.raw`\d[\d,]*(?:\.\d{1,2})?(?:\s?(?:[KkM]|million|thousand)\b)?`
const PER = String.raw`(?:\s?\/\s?(?:yr|year|y|mo|month|mth|user|seat|licen[cs]e)\b|\s(?:per|a)\s(?:year|month|user|seat)\b|\s?one-time\b)?`
const CODE = '(?:USD|EUR|GBP|ILS|NIS)'
export const AMT = new RegExp('(' + [
  String.raw`(?:US\$|\$|€|£|₪)\s?` + NUM + PER,
  NUM + String.raw`\s?` + CODE + String.raw`\b` + PER,
  String.raw`\b` + CODE + String.raw`\s?` + NUM + PER,
  String.raw`\b\d[\d,]*(?:\.\d+)?[KkM]\s?(?:\/\s?(?:yr|year|mo|month)\b|one-time\b|(?:per|a)\s(?:year|month)\b)`,   // 15K one-time
].join('|') + ')', 'g')
const DATES = new RegExp('(' + DATE + '|' + MONTH + ')', 'u')   // one capture group: split() relies on it
export function Amounts({ text }) {
  if (!text) return null
  // phones and addresses marked too (R202); dates as a date label, as in summaries (R236)
  return String(text).split(AMT).map((p, k) => k % 2 ? <b key={k} className="amt">{p}</b>
    : <React.Fragment key={k}>{p.split(DATES).map((q, j) => j % 2 ? <span key={j} className="dchip">{q}</span> : <ContactText key={j} text={q} />)}</React.Fragment>)
}
