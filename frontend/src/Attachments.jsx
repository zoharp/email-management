import React, { useEffect, useRef, useState } from 'react'
import { api } from './lib.js'

// Files attached to one email (R152). The list comes with the conversation; email saved before lists were kept (null)
// asks Gmail once, when it comes on screen. Each file has Open (online, in a new tab: PDF / pictures as they are,
// Word / Excel / PowerPoint / CSV / HTML / an attached email as a read-only page, R160) and ⬇ Download.
const ICON = (m) => (m === 'application/pdf' ? '📕' : m.startsWith('image/') ? '🖼️' : /sheet|excel|csv/.test(m) ? '📊'
  : /word|document/.test(m) ? '📄' : /presentation|powerpoint/.test(m) ? '📽️' : /zip|compressed/.test(m) ? '🗜️'
  : m === 'message/rfc822' ? '✉️' : m === 'text/calendar' ? '📅' : '📎')

export function size(n) {
  if (!n) return ''
  return n < 1024 ? `${n} B` : n < 1048576 ? `${Math.round(n / 1024)} KB` : `${(n / 1048576).toFixed(1)} MB`
}

export function Attachments({ id, list }) {
  const [files, setFiles] = useState(list); const [err, setErr] = useState(null); const [n, setN] = useState(0)
  const box = useRef(null)
  useEffect(() => { setFiles(list) }, [list])
  useEffect(() => {
    if (files) return undefined
    let live = true; setErr(null)
    const ob = new IntersectionObserver((es) => {
      if (!es.some((e) => e.isIntersecting)) return
      ob.disconnect(); api(`/messages/${encodeURIComponent(id)}/attachments`).then((x) => live && setFiles(x), (e) => live && setErr(e.message))
    }, { rootMargin: '300px' })
    ob.observe(box.current)
    return () => { live = false; ob.disconnect() }
  }, [id, files, n])
  if (files && !files.length) return null
  const url = (f) => `/api/messages/${encodeURIComponent(id)}/attachments/${encodeURIComponent(f.id)}`
  return <div ref={box} className="attachlist" aria-label="Attachments">
    {err && <span className="meta" role="alert">Attachments: {err} <button type="button" className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => setN(n + 1)}>Try again</button></span>}
    {files && files.map((f) => <span key={f.id} className="attachfile">
      <a className="attachopen" href={url(f) + '/view'} target="_blank" rel="noopener noreferrer" title={`Open ${f.name} online`}>
        <span aria-hidden="true">{ICON(f.mime || '')}</span><span className="attachname">{f.name}</span>{f.size ? <span className="meta">{size(f.size)}</span> : null}
      </a>
      <a className="attachdown" href={url(f) + '?download=1'} download={f.name} title={`Download ${f.name}`} aria-label={`Download ${f.name}`}>⬇</a>
    </span>)}
  </div>
}
