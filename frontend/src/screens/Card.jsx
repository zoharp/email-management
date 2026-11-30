import React from 'react'

// A person's or company's card (D52): About (facts) + How to work with them (your standing instructions).
// Saved on leaving the box. Used by Write the draft for everyone the reply goes to.
export function CardFields({ id, item, onSave, rows = 3, company = false }) {
  const box = (f, label, ph) => <div><label className="lbl" htmlFor={id + '-' + f}>{label}</label>
    <textarea id={id + '-' + f} className="ta" rows={rows} key={id + f + (item[f] || '')} defaultValue={item[f] || ''} placeholder={ph}
      onBlur={(e) => e.target.value !== (item[f] || '') && onSave({ [f]: e.target.value })} /></div>
  return <div className="stack" style={{ gap: 8 }}>
    {box('notes', 'About', company ? 'Contract, products they use, who decides, history…' : 'Who they are, what they care about, family, history…')}
    {box('instructions', 'How to work with them', company
      ? 'e.g. Always copy their QA lead. Formal tone. Never promise dates before checking with R&D.'
      : 'e.g. Write in Hebrew. Call him Mike. Short answers, no small talk. Copy Dana on pricing.')}
  </div>
}
