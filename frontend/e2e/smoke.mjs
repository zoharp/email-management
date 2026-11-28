// Browser smoke test against the running app (run_tests.bat starts it in demo mode).
// Phone (390x844) and desktop (1440x900). Saves screenshots to e2e/shots/. Exit code 1 on any failure.
import { chromium } from 'playwright'
import { mkdirSync } from 'fs'
import { fileURLToPath } from 'url'
const BASE = process.env.APP_URL || 'http://127.0.0.1:8040'
const SHOTS = fileURLToPath(new URL('./shots/', import.meta.url))
mkdirSync(SHOTS, { recursive: true })
const shot = (p, n) => p.screenshot({ path: SHOTS + n + '.png', fullPage: true })
const fails = []
const check = (ok, what) => { console.log((ok ? 'PASS ' : 'FAIL ') + what); if (!ok) fails.push(what) }

const browser = await chromium.launch()
for (const [name, vp] of [['phone', { width: 390, height: 844 }], ['desktop', { width: 1440, height: 900 }]]) {
  const page = await browser.newPage({ viewport: vp })
  const errors = []; page.on('pageerror', (e) => errors.push(e.message))
  await page.goto(BASE + '/#/review'); await page.waitForSelector('text=Support account for document review')
  check(await page.isVisible('text=Demo data'), `${name}: demo banner shown`)
  check(await page.isVisible('.hint'), `${name}: help hint on Review`)
  const scrollW = await page.evaluate(() => document.documentElement.scrollWidth)
  check(scrollW <= vp.width + 1, `${name}: no sideways scroll (${scrollW}px)`)
  await shot(page, `${name}-review`)
  for (const [route, text] of [['insights', 'Training records concern'], ['orgs', 'Halden Surgical'], ['people', 'Dana Whitlock'], ['tasks', 'New task'],
    ['playbook', 'Sender rules'], ['topics', 'What to look for'], ['settings', 'Handled label'], ['help', 'Start your day'], ['search?q=support%20account', 'Support account']]) {
    await page.goto(BASE + '/#/' + route); await page.waitForSelector(`text=${text}`, { timeout: 8000 }).then(() => check(true, `${name}: ${route}`), () => check(false, `${name}: ${route} shows "${text}"`))
    if (['insights', 'orgs'].includes(route)) await shot(page, `${name}-${route}`)
  }
  check(errors.length === 0, `${name}: no page errors ${errors.join(' | ')}`)
  await page.close()
}

// Approve flow (desktop): trash the newsletter, see it in Activity.
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
await page.goto(BASE + '/#/review'); await page.waitForSelector('text=Webinar: 10 tips')
const card = page.locator('.card', { hasText: 'Webinar: 10 tips' })
await card.locator('input[type=checkbox]').check()
await page.click('text=/Review 1 actions/')
await page.waitForSelector('text=Check before anything changes')
check(await page.isVisible('text=recoverable for 30 days'), 'preview lists the exact Trash target')
await shot(page, 'desktop-preview')
await page.click('text=Approve and run'); await page.waitForSelector('text=/Done: 1 of 1/')
check(!(await page.isVisible('text=Webinar: 10 tips')), 'trashed conversation left the Review list')
await page.goto(BASE + '/#/activity'); await page.waitForSelector('text=Webinar: 10 tips')
check(true, 'Activity shows the approved change')
await browser.close()
console.log(fails.length ? `\n${fails.length} FAILED` : '\nALL PASSED')
process.exit(fails.length ? 1 : 0)
