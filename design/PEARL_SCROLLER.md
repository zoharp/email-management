# Pearl scrollbar: how to use it in another app

For the developer adding it to **traceability-matrix** (the notes fit its React 18 code; `pearl.js` itself needs no framework).
First built in Orcanos Mail (R122, D71). The code at the end is complete: nothing else is needed.

## What it is

A scrollbar drawn as a string that bends around a pearl.

- The pearl shows the **percent** scrolled; the ring around it fills; the string behind it is dark.
- **Red knots** mark what matters. Hover names it, a click goes there. Knots that would touch become one ("+2 more here").
- Drag the pearl, or click the string to jump. Wheel, keyboard and touchpad keep working: the page really scrolls, and the
  pearl only follows.
- It springs when it moves; no animation when the computer asks for reduced motion.
- Phones, touch screens and windows under 900 px keep their own scrollbar. Nothing is printed.

## Where to use it

| Use it | Keep a simple bar |
|---|---|
| The main page, one pearl per screen | Side menus, dialogs, dropdowns, pickers |
| A long document, report or list | Anything under about 300 px high |
| A big table that scrolls up and down by itself | Anything that scrolls sideways (the pearl is vertical only) |

Keep knots rare and about one thing (Mail: only P1). When everything has a knot, nothing stands out.

## Add it to traceability-matrix

1. Save the two files below as `src/frontend/src/components/pearl.js` and `pearl.css`.
2. There the page does not scroll: **`.app-scroll`** does (App.jsx), under a fixed header, inside `.app`. So the bar goes in `.app`:

```jsx
import { attachPearl } from './components/pearl'
import './components/pearl.css'

const scrollRef = useRef(null)
useEffect(() => {
  const scroller = scrollRef.current
  if (!scroller) return undefined
  return attachPearl({ scroller, host: scroller.parentElement, top: () => scroller.offsetTop })
}, [])
// ...
<div className="app-scroll" ref={scrollRef}>
```

```css
.app { position: relative; }
.app > .pearl { --pearl-bottom: 72px; }          /* clear of the Intercom launcher */
.app-scroll.pearl-on { padding-right: 60px; }    /* room for the bar; full-width bands may want it on their inner content */
```

3. Check each of these there, none is tested yet:
   - **Pages that scroll inside themselves** (Dashboard, Document Control tree, DHF): `.app-scroll` has nothing to scroll there, so
     the pearl hides. To have it on such a page, attach a second one to that box.
   - **Sticky toolbars and headers** inside `.app-scroll`, and full-width pages (matrix): the right padding narrows them by 60 px.
   - **Popups and drawers**: the pearl is at `z-index: 4`. It must stay under every overlay, and not cover `PresenceRail` / `ChatDock`.
   - **Any right-to-left language**: the bar is always on the right (`right:0`).
   - **Tests** (jsdom): it needs `matchMedia`, `ResizeObserver` and `MutationObserver`; mock `./components/pearl`.

## Knots

Put `data-pearl="name"` on any element inside the scroller. It becomes a knot and disappears with the element:

```jsx
<span data-pearl={gap ? `${req.key}: no test` : undefined}>...</span>
```

Ideas for traceability-matrix: requirements with no test (matrix), open review comments (documents), high residual risk (risk),
failed steps (validation). One kind per screen.

**Virtual or paged lists** have no element for rows off screen, so give the positions yourself:

```js
attachPearl({ scroller, host, marks: () => gaps.map((g) => ({
  at: g.index / rows.length, label: g.key, go: () => listRef.current.scrollToItem(g.index) })) })
```

`marks` is called again when the content or size changes.

## Options

| Option | Default | Meaning |
|---|---|---|
| `scroller` | `window` | `window` or the element that scrolls |
| `host` | `document.body` | Where the bar is put. For an element scroller: its `position:relative` parent, which must not scroll itself |
| `root` | body, or the scroller | Where to look for `data-pearl`, and what to watch for changes |
| `top` | `() => 0` | Pixels kept free above the bar (a sticky or fixed header) |
| `marks` | `null` | Own knot positions instead of `data-pearl` |
| `media` | 900 px or more, with a mouse | Where the pearl replaces the normal bar |

It returns a function that removes everything. The scroller (for `window`: `<html>`) has the class `pearl-on` while the
pearl replaces its bar. Colours: `--pearl-past`, `--pearl-rest`, `--pearl-ring`, `--pearl-knot`, `--pearl-body`, `--pearl-ink` on `.pearl`.

**When the page itself scrolls**, as in Orcanos Mail:

```js
attachPearl({ root: document.querySelector('.main'),
  top: () => document.querySelector('.topwrap').getBoundingClientRect().bottom })
```

## The simple bar for small areas

Rounded, and shown only with the mouse over the area (or keyboard focus in it). Its space is always kept, so nothing moves.

```css
:root{--thumb:#CFC6E6}
@property --bar{syntax:"<color>";inherits:true;initial-value:transparent}
*{--bar:transparent}
:hover,:focus-visible,:has(:focus-visible){--bar:var(--thumb)}
::-webkit-scrollbar{width:16px;height:16px;background:transparent}
::-webkit-scrollbar-track,::-webkit-scrollbar-corner{background:transparent}
::-webkit-scrollbar-button{display:none;width:0;height:0}
::-webkit-scrollbar-thumb{background:var(--bar) content-box;border:3px solid transparent;border-radius:999px;min-height:40px;min-width:40px}
::-webkit-scrollbar-thumb:hover{background-color:#9C86CF}
::-webkit-scrollbar-thumb:active{background-color:#5C35A8}
@supports not selector(::-webkit-scrollbar){*{scrollbar-width:thin;scrollbar-color:transparent transparent}:hover,:has(:focus-visible){scrollbar-color:var(--thumb) transparent}}
```

- `scrollbar-width` / `scrollbar-color` outside the `@supports` block turn this styling off in Chrome and Edge (`none` is fine).
- `@property` is required: Chrome does not repaint the thumb when only its own `:hover` rule changes.

## What was tested

In Chromium: page pearl (percent, click, drag, knots, narrow window; `frontend/e2e/smoke.mjs` in Orcanos Mail) and a
pearl on an element (click, knot, wheel, content that shrinks, removal), and the simple bar appearing and going. Not tested: Firefox, Safari, and
inside traceability-matrix.

## pearl.js

```js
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
```

## pearl.css

```css
/* Pearl scrollbar (pearl.js, R122). Colours: override the --pearl-* variables on .pearl. */
.pearl{--pearl-past:#5C35A8;--pearl-rest:#CFC6E6;--pearl-ring:#F5A623;--pearl-knot:#d0342c;--pearl-body:#fff;--pearl-ink:#3D2070;
  position:absolute;right:0;bottom:var(--pearl-bottom,0px);width:56px;z-index:4;cursor:grab;touch-action:none;user-select:none}
.pearl.page{position:fixed}
.pearl[hidden]{display:none}
.pearl:active{cursor:grabbing}
.pearl svg{position:absolute;inset:0;width:100%;height:100%;display:block;overflow:visible}
.pearl path{fill:none;stroke-width:5;stroke-linecap:round}
.pearl-past{stroke:var(--pearl-past)}
.pearl-rest{stroke:var(--pearl-rest)}
.pearl g circle{fill:var(--pearl-knot);stroke:#fff;stroke-width:2}
.pearl .pearl-body{fill:var(--pearl-body);stroke:#DDD4F0;stroke-width:1;filter:drop-shadow(0 1px 3px rgba(26,22,49,.18))}
.pearl .pearl-track{fill:none;stroke:#EAE5F5;stroke-width:4}
.pearl .pearl-ring{fill:none;stroke:var(--pearl-ring);stroke-width:4;stroke-linecap:round}
.pearl text{font:700 13px Inter,system-ui,sans-serif;font-variant-numeric:tabular-nums;fill:var(--pearl-ink)}
.pearl:hover .pearl-body{stroke:var(--pearl-past)}
.pearl-tip{position:absolute;right:58px;width:max-content;max-width:280px;background:#241747;color:#fff;border-radius:8px;padding:6px 10px;font:500 13px/1.35 Inter,system-ui,sans-serif;pointer-events:none}
.pearl-tip[hidden]{display:none}
/* The normal bar is hidden only where the pearl works. */
.pearl-on{scrollbar-width:none}
.pearl-on::-webkit-scrollbar{display:none}
@media print{.pearl{display:none}}
```
