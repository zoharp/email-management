import React, { useEffect, useRef, useState, useSyncExternalStore } from 'react'
import { api } from './lib.js'

// Text / Formatted: one choice for every screen, remembered on this device
const KEY = 'om-email-view'
let view = 'text'
try { if (localStorage.getItem(KEY) === 'html') view = 'html' } catch {}
const subs = new Set()
const setView = (v) => { view = v; try { localStorage.setItem(KEY, v) } catch {}; subs.forEach((f) => f()) }
const useView = () => useSyncExternalStore((f) => { subs.add(f); return () => subs.delete(f) }, () => view)

// Emails read from Gmail in this visit (the last 40), so folding or coming back does not read them again
const cache = new Map()
function load(id) {
  if (cache.has(id)) return cache.get(id)
  const p = api(`/messages/${encodeURIComponent(id)}/formatted`)
  cache.set(id, p); p.catch(() => cache.delete(id))
  if (cache.size > 40) cache.delete(cache.keys().next().value)
  return p
}

export function EmailView() {
  const v = useView()
  return <span className="emailview" role="group" aria-label="Show emails as">
    {[['text', 'Text'], ['html', 'Formatted']].map(([k, l]) => <button key={k} type="button" className={'pill homepill' + (v === k ? ' on' : '')} aria-pressed={v === k} onClick={() => setView(k)}>{l}</button>)}
  </span>
}

// children = the plain text: shown in Text, and whenever the formatted email is not available
export function EmailBody({ id, children }) {
  return useView() === 'html' ? <Formatted key={id} id={id}>{children}</Formatted> : children
}

function Formatted({ id, children }) {
  const [d, setD] = useState(null); const [err, setErr] = useState(null); const [images, setImages] = useState(false); const [n, setN] = useState(0)
  const box = useRef(null)
  useEffect(() => {   // read from Gmail only when the email is on screen: a long conversation is not read all at once
    let live = true; setErr(null)
    const ob = new IntersectionObserver((es) => {
      if (!es.some((e) => e.isIntersecting)) return
      ob.disconnect(); load(id).then((x) => live && setD(x), (e) => live && setErr(e.message))
    }, { rootMargin: '300px' })
    ob.observe(box.current)
    return () => { live = false; ob.disconnect() }
  }, [id, n])
  return <div ref={box} className="emailhtml">
    {!d && children}
    {!d && !err && <div className="meta">Loading the formatted email from Gmail…</div>}
    {err && <div className="meta" role="alert">{err} Showing the text. <button type="button" className="lnk" style={{ padding: 0, minHeight: 0 }} onClick={() => setN(n + 1)}>Try again</button></div>}
    {d && d.remote > 0 && !images && <div className="emailbar"><span>Images from the web are not loaded: loading them can tell the sender you opened the email.</span>
      <button type="button" className="btn2 small" onClick={() => setImages(true)}>Show images ({d.remote})</button></div>}
    {d && d.missing > 0 && <div className="meta">{d.missing === 1 ? 'One picture' : d.missing + ' pictures'} inside this email could not be shown. Open it in Gmail to see {d.missing === 1 ? 'it' : 'them'}.</div>}
    {d && <Frame key={images ? 'on' : 'off'} html={d.html} images={images} />}
  </div>
}

// NEVER add allow-scripts here: together with allow-same-origin (needed to measure the height) an email could act as this app.
const SANDBOX = 'allow-same-origin allow-popups allow-popups-to-escape-sandbox'
const CSS = `html,body{margin:0;background:#fff}body{font:14px/1.5 Inter,system-ui,Arial,sans-serif;color:#1a1433;overflow-wrap:anywhere;padding:2px 0 4px}#om-email{display:flow-root}
img{max-width:100%}img[height]:not([width]){width:auto}a{color:#5b3fd6}pre{white-space:pre-wrap}summary{cursor:pointer;color:#6b6685;font-size:12px;margin:8px 0}
blockquote{margin:0 0 0 8px;padding-left:10px;border-left:2px solid #ddd8ef}`

function Frame({ html, images }) {
  const ref = useRef(null); const [h, setH] = useState(60); const ro = useRef(null)
  useEffect(() => () => ro.current?.disconnect(), [])
  const doc = `<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:${images ? ' https:' : ''}; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'"><meta name="referrer" content="no-referrer"><style>${CSS}</style></head><body><div id="om-email">${html}</div></body></html>`
  function onLoad() {
    const root = ref.current?.contentDocument; const el = root?.getElementById('om-email'); if (!el) return
    const fit = () => { const bar = root.documentElement.scrollWidth > root.documentElement.clientWidth ? 18 : 0; setH(Math.min(20000, Math.ceil(Math.max(el.scrollHeight, el.getBoundingClientRect().height)) + 10 + bar)) }
    ro.current?.disconnect(); ro.current = new ResizeObserver(fit); ro.current.observe(el); fit()
  }
  return <iframe ref={ref} title="Formatted email" sandbox={SANDBOX} referrerPolicy="no-referrer" srcDoc={doc} onLoad={onLoad} style={{ height: h }} />
}

// Plain text of an email, with the *bold* marks Gmail writes into the text part shown as bold, not as stars.
// A mark: * after a space / line start, before a letter, closed within the same paragraph by a * not followed by a letter.
const BOLD = /(?<![\w*])\*(?=[^\s*])((?:[^*\n]|\n(?![ \t]*\n)){1,400}?)\*(?![\w*])/g
export function PlainText({ text }) {
  const s = String(text || ''); const out = []; let last = 0; let k = 0
  for (const m of s.matchAll(BOLD)) {
    if (m.index > last) out.push(s.slice(last, m.index))
    out.push(<b key={k++}>{m[1].replace(/[ \t]+$/, '')}</b>)
    last = m.index + m[0].length
  }
  out.push(s.slice(last))
  return <>{out}</>
}
