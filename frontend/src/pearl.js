// Pearl: a scrollbar as a string that bends around a pearl (R122, D71). The pearl shows the percent, the ring around it
// fills, red knots mark what matters (click one to go there). No framework: attachPearl(options) returns a detach function.
// How to use it in another app: design/PEARL_SCROLLER.md.
const NS = 'http://www.w3.org/2000/svg'
const clamp = (v, a, b) => Math.min(b, Math.max(a, v))
const PAD = 30          // the pearl's centre stays this far from both ends of the string
const FINE = '(min-width:900px) and (hover:hover) and (pointer:fine)'

export function attachPearl({
  scroller = window,    // window, or an element that scrolls
  host = document.body, // where the bar is put; for an element scroller: its position:relative parent, which must not scroll
  root = scroller === window ? document.body : scroller,   // where the content (and its knots) lives
  top = () => 0,        // px kept free above the bar, e.g. under a sticky header (the header's bottom edge in the window)
  marks = null,         // () => [{ at: 0..1, label, go() }] for virtual lists; default: every [data-pearl="label"] in root
  media = FINE,         // only where this matches; elsewhere the normal scrollbar stays
} = {}) {
  const win = scroller === window, box = win ? document.documentElement : scroller
  const mq = window.matchMedia(media), calm = window.matchMedia('(prefers-reduced-motion:reduce)')
  const make = (tag, attrs, into) => { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); into.append(e); return e }

  const rail = document.createElement('div')
  rail.className = 'pearl' + (win ? ' page' : '')
  rail.setAttribute('role', 'scrollbar'); rail.setAttribute('aria-orientation', 'vertical'); rail.setAttribute('aria-label', 'Scroll')
  rail.setAttribute('aria-valuemin', 0); rail.setAttribute('aria-valuemax', 100)
  const svg = make('svg', { 'aria-hidden': 'true' }, rail)
  const rest = make('path', { class: 'pearl-rest' }, svg), past = make('path', { class: 'pearl-past' }, svg)
  const knotsG = make('g', {}, svg), bead = make('g', { class: 'pearl-bead' }, svg)
  make('circle', { r: 21, class: 'pearl-body' }, bead); make('circle', { r: 17, class: 'pearl-track' }, bead)
  const ring = make('circle', { r: 17, class: 'pearl-ring', transform: 'rotate(-90)', pathLength: 100 }, bead)
  const text = make('text', { y: 5, 'text-anchor': 'middle' }, bead)
  const tip = document.createElement('div'); tip.className = 'pearl-tip'; tip.hidden = true; rail.append(tip)
  host.append(rail)

  let W = 0, H = 0, ease = 0, vel = 0, raf = 0, last = 0, knots = [], drag = null, queued = 0
  const max = () => Math.max(0, box.scrollHeight - box.clientHeight)
  const pos = () => (max() ? clamp(box.scrollTop / max(), 0, 1) : 0)
  const scrollTo = (y) => { box.scrollTop = y }
  const Y = (f) => PAD + f * (H - 2 * PAD)

  function draw() {
    const c = Y(ease), sx = W - 14, p = Math.round(pos() * 100)
    const X = (y) => sx - 32 * Math.exp(-(((y - c) / 29) ** 2))
    const line = (a, b) => { let d = ''; for (let y = a; y < b; y += 3) d += (d ? 'L' : 'M') + X(y).toFixed(1) + ' ' + y.toFixed(1); return d + (d ? 'L' : 'M') + X(b).toFixed(1) + ' ' + b.toFixed(1) }
    past.setAttribute('d', line(4, c)); rest.setAttribute('d', line(c, H - 4))
    knots.forEach((k) => { k.el.setAttribute('cx', X(k.y)); k.el.setAttribute('cy', k.y) })
    const st = clamp(Math.abs(vel) * 0.04, 0, 0.14)   // stretches a little when it moves fast
    bead.setAttribute('transform', `translate(${sx - 11} ${c.toFixed(1)}) scale(${1 - st / 2} ${1 + st})`)
    ring.style.strokeDasharray = pos() * 100 + ' 100'; ring.style.opacity = p ? 1 : 0
    text.textContent = p; rail.setAttribute('aria-valuenow', p)
  }
  function spring(now) {
    const dt = Math.min(32, now - last) / 1000, to = pos(); last = now
    for (let i = 0; i < 4; i++) { vel += ((to - ease) * 520 - vel * 32) * dt / 4; ease += vel * dt / 4 }
    if (Math.abs(to - ease) < 0.0008 && Math.abs(vel) < 0.01) { ease = to; vel = 0; raf = 0 } else raf = requestAnimationFrame(spring)
    ease = clamp(ease, -0.01, 1.01); draw()
  }
  function move() {
    if (rail.hidden) return
    if (calm.matches) { ease = pos(); vel = 0; return draw() }
    if (!raf) { last = performance.now(); raf = requestAnimationFrame(spring) }
  }
  function found() {
    if (marks) return marks()
    const b = win ? -box.scrollTop : box.getBoundingClientRect().top - box.scrollTop
    return [...root.querySelectorAll('[data-pearl]')].filter((e) => e.getClientRects().length).map((e) => {
      const y = e.getBoundingClientRect().top - b
      return { at: clamp(y / Math.max(1, box.scrollHeight), 0, 1), label: e.dataset.pearl, go: () => scrollTo(y - box.clientHeight / 3) }
    })
  }
  const ro = new ResizeObserver(() => later()), seen = new WeakSet()
  const watch = (e) => { if (!seen.has(e)) { seen.add(e); ro.observe(e) } }
  function layout() {
    queued = 0
    watch(root); watch(box); if (!win) [...box.children].forEach(watch)   // an element's own size does not change when its content grows
    const on = mq.matches
    ;(win ? box : scroller).classList.toggle('pearl-on', on)
    rail.hidden = !on || max() < 24
    if (rail.hidden) return
    rail.style.top = top() + 'px'
    W = rail.clientWidth; H = rail.clientHeight
    if (H < 120) { rail.hidden = true; return }
    knots = []
    found().sort((a, b) => a.at - b.at).forEach((m) => {     // knots that would touch become one: "3 here"
      const y = Y(m.at), prev = knots[knots.length - 1]
      if (prev && y - prev.y < 11) prev.all.push(m); else knots.push({ y, all: [m] })
    })
    knotsG.replaceChildren(); knots.forEach((k) => { k.el = make('circle', { r: 5.5 }, knotsG) })
    if (!raf) ease = pos()
    draw()
  }
  const later = () => { if (!queued) queued = requestAnimationFrame(layout) }
  const at = (e) => e.clientY - rail.getBoundingClientRect().top
  const near = (y) => knots.reduce((b, k) => (Math.abs(k.y - y) <= 9 && (!b || Math.abs(k.y - y) < Math.abs(b.y - y)) ? k : b), null)
  function show(k) {
    tip.hidden = !k; if (!k) return
    tip.textContent = k.all[0].label + (k.all.length > 1 ? ` (+${k.all.length - 1} more here)` : '')
    tip.style.top = clamp(k.y - tip.offsetHeight / 2, 0, H - tip.offsetHeight) + 'px'
  }
  const on = {
    pointerdown(e) {
      if (e.button) return
      const y = at(e), off = y - Y(ease), grab = Math.abs(off) <= 24, k = near(y)
      rail.setPointerCapture(e.pointerId)
      drag = { y, off: grab ? off : 0, knot: k, moved: false }
      if (!k && !grab) scrollTo((y - PAD) / (H - 2 * PAD) * max())
    },
    pointermove(e) {
      const y = at(e)
      if (drag && (drag.moved || Math.abs(y - drag.y) > 3)) { drag.moved = true; show(null); scrollTo(clamp((y - drag.off - PAD) / (H - 2 * PAD), 0, 1) * max()) }
      else if (!drag) show(near(y))
    },
    pointerup() { const d = drag; drag = null; if (d && !d.moved && d.knot) d.knot.all[0].go() },
    pointercancel() { drag = null },
    pointerleave() { if (!drag) show(null) },
    mousedown(e) { e.preventDefault() },      // like a normal scrollbar: the text box you type in keeps the cursor
  }
  Object.keys(on).forEach((n) => rail.addEventListener(n, on[n]))
  const wheel = (e) => { e.preventDefault(); scrollTo(box.scrollTop + e.deltaY * (e.deltaMode ? 16 : 1)) }
  if (!win) rail.addEventListener('wheel', wheel, { passive: false })   // over a page bar the page scrolls by itself
  scroller.addEventListener('scroll', move, { passive: true })
  window.addEventListener('resize', later); mq.addEventListener('change', later)
  const mo = new MutationObserver((list) => { if (list.some((m) => !rail.contains(m.target))) later() })
  mo.observe(root, { childList: true, subtree: true, attributes: true, attributeFilter: ['data-pearl', 'class', 'open', 'hidden'] })
  layout()
  return () => {
    cancelAnimationFrame(raf); cancelAnimationFrame(queued); ro.disconnect(); mo.disconnect()
    scroller.removeEventListener('scroll', move); window.removeEventListener('resize', later); mq.removeEventListener('change', later)
    ;(win ? box : scroller).classList.remove('pearl-on'); rail.remove()
  }
}
