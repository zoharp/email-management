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
  check(await page.isVisible('h1 .hint .hint-i'), `${name}: help hint icon on Review`)
  if (name === 'desktop') {
    await page.hover('h1 [data-hint="review"] .hint-i')
    check(await page.isVisible('.hint-card >> text=One card per conversation'), `${name}: hint card opens on hover`)
    await page.mouse.move(0, 0)
  }
  await page.click('h1 [data-hint="review"] .hint-i')
  check(await page.isVisible('.hint-card >> text=One card per conversation'), `${name}: hint card opens on tap`)
  await page.click('h1.h1', { position: { x: 2, y: 2 } })
  if (name === 'desktop') {
    // Side menu (R239): email under the logo, foldable sections, pinned bottom box, no Gmail/Claude lines.
    check(await page.locator('.side .brandmail').isVisible(), `${name}: side menu shows the signed-in email`)
    const cust = page.locator('.side .nav', { hasText: 'Customers' }).first(); const sec = page.locator('.side .navsec', { hasText: 'Relationships' })
    check(await cust.isVisible(), `${name}: side menu: Customers shown`)
    await sec.click(); check(await cust.count() === 0 || !(await cust.isVisible()), `${name}: side menu: a folded section hides its items`)
    await sec.click(); check(await cust.isVisible(), `${name}: side menu: a section opens again`)
    await page.evaluate(() => localStorage.removeItem('om-nav-folded'))
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight))
    const fb = await page.locator('.side .navfoot').boundingBox()
    check(fb && fb.y + fb.height <= vp.height + 1, `${name}: side menu bottom box stays in the window`)
    check(await page.locator('.side .acctlight').count() === 0, `${name}: side menu has no Gmail / Claude status lines`)
    await page.evaluate(() => window.scrollTo(0, 0))
  }
  const scrollW = await page.evaluate(() => document.documentElement.scrollWidth)
  check(scrollW <= vp.width + 1, `${name}: no sideways scroll (${scrollW}px)`)
  await shot(page, `${name}-review`)
  check(await page.isVisible('.rv-gist >> nth=0'), `${name}: Review card shows a one-line description`)
  // How long ago, on every card (R98).
  const ages = await page.locator('.rv-sum .meta').allTextContents()
  check(ages.length > 0 && ages.every((t) => / · (today|yesterday|\d+ days ago)( · \d+ msgs)?( · \d+ in Inbox)?( · 📎 \d+)?$/.test(t)), `${name}: Review cards show how long ago`)
  // Today's mail stands out (R157): only the word today gets the yellow mark.
  const marked = await page.locator('.rv-sum .meta .agoToday').allTextContents()
  check(marked.every((t) => t === 'today'), `${name}: only today is highlighted`)
  // 3-month line (R166): one per card, the dot inside the line
  const lines = await page.locator('.rv-sum .meta .yearLine').evaluateAll((els) => els.map((e) => Number(e.dataset.x)))
  check(lines.length === ages.length && lines.every((x) => x >= 0 && x <= 1), `${name}: Review cards show the 3-month line`)
  // To me / Cc (R173): a role tag on the cards, only the three names
  const hasRole = await page.waitForSelector('.tag.role-to, .tag.role-cc, .tag.role-other', { timeout: 8000 }).then(() => true, () => false)
  const roles = await page.locator('.tag.role-to, .tag.role-cc, .tag.role-other').allTextContents()
  check(hasRole && roles.every((t) => ['To me', 'Cc', 'Group'].includes(t)), `${name}: Review cards show To me / Cc`)
  // Attachments (R196): 📎 N on the From line; the open card lists the files of every email, also older ones
  const kc = page.locator('.card', { hasText: 'Renewal signed' }).first()
  check(/· 📎 1/.test(await kc.locator('.rv-sum .meta').first().textContent()), `${name}: Review card shows 📎 and the number of files`)
  await kc.locator('button.rv-chev').click()
  const pdf = kc.locator('.cardfiles a.attachopen', { hasText: 'Kestrel renewal 2027 - signed.pdf' })
  check(await pdf.waitFor({ timeout: 8000 }).then(() => true, () => false) && /\/view$/.test(await pdf.getAttribute('href')), `${name}: open Review card lists the attachments`)
  await kc.locator('button.rv-chev').click()
  // Note on an email (R219): 📝 on the card → short note shown under the card, Remove takes it away
  await kc.locator('button[aria-label="Add note"]').click()
  await kc.locator('input[aria-label="Note on this email"]').fill('Smoke note: call Thursday')
  await kc.locator('button:has-text("Save note")').click()
  check(await kc.locator('.thread-note', { hasText: 'Smoke note: call Thursday' }).waitFor({ timeout: 8000 }).then(() => true, () => false), `${name}: Review card keeps a note`)
  await kc.locator('button[aria-label="Edit note"]').click(); await kc.locator('button:has-text("Remove")').click()
  check(await kc.locator('.thread-note').waitFor({ state: 'detached', timeout: 8000 }).then(() => true, () => false), `${name}: Review card note removed`)
  // Who wrote (R145): every card starts with From: and the sender
  check(ages.every((t) => /^From: \S/.test(t)), `${name}: Review cards show From`)
  // Review remembers the last range after a reload (D38), then goes back to Today for the rest of the test.
  await page.click('[aria-label="Date range"] button:has-text("Last 90 days")'); await page.reload()
  await page.waitForSelector('[aria-label="Date range"] button.on:has-text("Last 90 days")', { timeout: 8000 }).then(() => check(true, `${name}: Review remembers the range`), () => check(false, `${name}: Review remembers the range`))
  // Topic chips (R179): a click hides that topic's cards and is remembered; Show all brings them back
  if (await page.waitForSelector('.topic-filter .tf-chip', { timeout: 8000 }).then(() => true, () => false)) {
    // R222: the chips sit in the Order by bar
    check(await page.locator('.review-bar .topic-filter').count() === 1, `${name}: Review topic chips in the Order by bar`)
    const cards = () => page.locator('.rv-sum').count()
    const before = await cards()
    const chip = page.locator('.topic-filter .tf-chip').first(); const label = (await chip.textContent()).trim()
    await chip.click(); await page.reload()
    const off = page.locator('.topic-filter .tf-chip.off', { hasText: label })
    const kept = await off.waitFor({ timeout: 8000 }).then(() => true, () => false)
    check(kept && await off.getAttribute('aria-pressed') === 'false' && await cards() <= before, `${name}: Review hides a topic and remembers it`)
    await page.click('.topic-filter button:has-text("Show all")')
    check(await cards() === before && !(await page.locator('.topic-filter .tf-chip.off').count()), `${name}: Review Show all topics`)
  }
  // Order by (R127): Priority = the server's order; dates run the right way; the choice survives a reload
  {
    const rows = await page.evaluate(() => {
      const ms = []; return fetch('/api/status').then((r) => r.json()).then((s) => {
        const e = new Date(s.today + 'T12:00:00'); e.setDate(e.getDate() - 89)
        return fetch(`/api/review?start=${e.toISOString().slice(0, 10)}&end=${s.today}`) }).then((r) => r.json()).then((d) => { d.items.forEach((i) => ms.push([i.from + '|' + i.date_ms, i.date_ms])); return ms })
    })
    const pill = (l) => page.locator('[aria-label="Order"] button', { hasText: l })
    await page.click('[aria-label="Filter by action"] button:has-text("All ·")').catch(() => {})
    // Cards show sender and date, not the time in ms: compare by the sender order
    const senders = () => page.locator('.rv-sum > .meta').allTextContents().then((xs) => xs.map((x) => x.split(' · ')[0].replace(/^From: /, '').replace(/ <[^>]*>$/, '')))
    const same = async (want, label) => check(JSON.stringify(await senders()) === JSON.stringify(want.map((x) => x[0].split('|')[0])), `${name}: Review order: ${label}`)
    check(rows.length > 2, `${name}: Review order has rows to sort`)
    check(await pill('Priority').getAttribute('aria-pressed') === 'true', `${name}: Review order is Priority by default`)
    await same(rows, 'Priority is the server order')
    await pill('Newest').click(); await same([...rows].sort((a, b) => b[1] - a[1]), 'Newest')
    await pill('Oldest').click(); await same([...rows].sort((a, b) => a[1] - b[1]), 'Oldest')
    await page.reload(); await page.waitForSelector('.rv-sum')
    check(await pill('Oldest').getAttribute('aria-pressed') === 'true', `${name}: Review remembers the order`)
    await pill('Priority').click()
  }
  await page.click('[aria-label="Date range"] button:has-text("Today")'); await page.waitForSelector('text=Support account for document review')
  await page.click('button.rv-chev >> nth=0')
  // Reply on the card: write it, AI (template without a key), Undo, kept when closed, save and send show it first (R119).
  await page.click('button:text-is("Reply") >> nth=0'); const rb = page.locator('.replybox'); const rt = rb.locator('textarea')
  await rt.waitFor({ timeout: 8000 }); await rt.fill('Smoke: my own words')
  await rb.locator('button:has-text("Write with AI")').click()
  await rb.locator('button:has-text("Undo AI text")').waitFor({ timeout: 8000 })
  check(await rt.inputValue() !== 'Smoke: my own words', `${name}: Review reply: AI writes the text`)
  check(await rb.locator('select[aria-label="How much the AI may change your words"]').count() === 1, `${name}: Review reply: Improve / Polish only switch (R198)`)
  check(await rb.locator('textarea[aria-label="Your reply"]').getAttribute('dir') === 'auto', `${name}: Review reply: Hebrew reads right to left (R218)`)
  check(await rb.locator('button[aria-label="Bold"]').count() === 1 && await rb.locator('button[aria-label="Bullet list"]').count() === 1, `${name}: Review reply: formatting bar (R231)`)
  check(await rb.locator('.ai-note').count() === 0, `${name}: Review reply: no AI note from the template (R218)`)
  await shot(page, `${name}-review-reply`)
  await rb.locator('button:has-text("Undo AI text")').click()
  check(await rt.inputValue() === 'Smoke: my own words', `${name}: Review reply: Undo brings back what I wrote`)
  await page.click('button:has-text("Close reply")'); await page.click('button:text-is("Reply") >> nth=0'); await rt.waitFor()
  check(await rt.inputValue() === 'Smoke: my own words', `${name}: Review reply: text kept when closed`)
  check(await page.evaluate(() => document.documentElement.scrollWidth) <= vp.width + 1, `${name}: Review reply: no sideways scroll`)
  for (const [b, title] of [['Save as Gmail draft', 'Save this draft in Gmail?'], ['Send…', 'Send this email?']]) {
    const btn = rb.locator(`button:has-text("${b}")`); if (b === 'Send…' && !await btn.count()) continue
    await btn.click(); const m = page.locator('.modal', { hasText: title }); await m.waitFor({ timeout: 8000 })
    check((await m.locator('.body').innerText()).startsWith('Smoke: my own words'), `${name}: Review reply: ${b} shows the exact text first`)   // earlier emails quoted under it (R151)
    await m.locator('button:has-text("Back")').click()
  }
  await page.click('button:has-text("Close reply")')
  // Forward on the card: needs a person, shows the whole email first, Back sends nothing, the reply text is kept (D74).
  { let approved = 0; await page.route('**/api/send/approve', (r) => { approved++; return r.abort() })
    await page.click('button:text-is("Forward") >> nth=0'); await rb.locator('[id$="fwd-to"]').waitFor({ timeout: 8000 })
    check(await rb.locator('button:has-text("Send…")').isDisabled() && !await rb.locator('button:has-text("Save as Gmail draft")').count(), `${name}: Forward needs someone in To`)
    await rb.locator('[id$="fwd-to"]').fill('fwd.smoke@example.test'); await rb.locator('[id$="fwd-to"]').press('Enter'); await rb.locator('[id$="fwd-note"]').fill('Smoke note')
    await rb.locator('button:has-text("Send…")').click(); const m = page.locator('.modal', { hasText: 'Forward this email?' }); await m.waitFor({ timeout: 8000 })
    const b = await m.locator('#send-body').innerText()
    check(b.startsWith('Smoke note') && b.includes('Forwarded message') && /fwd\.smoke@/.test(await m.locator('#send-to').innerText()), `${name}: Forward shows note, original email and To`)
    check(await m.evaluate((x) => x.scrollWidth <= x.clientWidth + 1), `${name}: Forward box fits`); await shot(page, `${name}-forward`)
    await m.locator('button:has-text("Back")').click(); check(approved === 0, `${name}: Forward: Back sends nothing`)
    check(await page.evaluate(() => document.documentElement.scrollWidth) <= vp.width + 1, `${name}: Forward: no sideways scroll`)
    await rb.locator('label:has-text("Reply") input').first().check(); check(await rt.inputValue() === 'Smoke: my own words', `${name}: Forward keeps the reply text apart`)
    await page.unroute('**/api/send/approve'); await page.click('button:has-text("Close reply")') }
  // R214: 🔗 Data source in the reply box: search the library, Add puts "Name: link" into the text
  {
    await page.click('button:text-is("Reply") >> nth=0'); await rt.waitFor({ timeout: 8000 })
    const url = `https://kb.smoke.test/${name}-guide`
    await page.request.post(BASE + '/api/data-sources', { data: { url, name: `Smoke guide ${name}`, description: 'validation steps for smoke' } })
    await rb.locator('button:has-text("Data source")').click()
    const dlg = page.locator('[role="dialog"][aria-label="Add a data source"]')
    await dlg.getByLabel('Search data sources').fill(`smoke guide ${name}`)
    const add = dlg.locator('.ds-line', { hasText: `Smoke guide ${name}` }).getByRole('button', { name: 'Add' })
    check(await add.waitFor({ timeout: 6000 }).then(() => true, () => false), `${name}: data source found by search (R214)`)
    await add.click()
    check((await rt.inputValue()).includes(`Smoke guide ${name}: ${url}`), `${name}: data source link put into the reply (R214)`)
    const p2 = await browser.newPage({ viewport: page.viewportSize() }); await p2.goto(BASE + '/#/sources')
    check(await p2.locator('.ds-line', { hasText: `Smoke guide ${name}` }).waitFor({ timeout: 8000 }).then(() => true, () => false), `${name}: Data sources screen lists it (R214)`)
    await shot(p2, `${name}-data-sources`); await p2.close()
    const id = (await (await page.request.get(BASE + '/api/data-sources/keys')).json())[url.toLowerCase()]
    if (id) await page.request.delete(BASE + '/api/data-sources/' + id)
    await rt.fill('Smoke: my own words'); await page.click('button:has-text("Close reply")')
  }
  await page.click('button:has-text("Teach AI") >> nth=0')
  await page.waitForSelector('text=What the app already knows').then(() => check(true, `${name}: Teach AI dialog opens`), () => check(false, `${name}: Teach AI dialog opens`))
  check(await page.locator('.modal', { hasText: 'Playbook → Sender rules' }).count() > 0, `${name}: Teach AI says keep/junk rules go to Sender rules`)
  await page.fill('#teach-body', 'Smoke test: what this is.'); await page.click('.modal button:has-text("Save")')
  await page.waitForSelector('text=What the app already knows', { state: 'detached' }).then(() => check(true, `${name}: Teach AI saves`), () => check(false, `${name}: Teach AI saves`))
  await page.goto(BASE + '/#/playbook?tab=taught'); await page.waitForSelector('text=Smoke test: what this is.', { timeout: 8000 }).then(() => check(true, `${name}: taught item in Playbook`), () => check(false, `${name}: taught item in Playbook`))
  // Knowledge page: add a local file as a source, write the page (no API key in tests -> plain page).
  await page.evaluate(() => fetch('/api/knowledge', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ term: 'Smoke Knowledge' }) }))
  await page.goto(BASE + '/#/knowledge/smoke-knowledge'); await page.waitForSelector('text=Add source')
  await page.fill('input[aria-label="Folder, file or web address"]', fileURLToPath(new URL('../../user-manual/HELP.md', import.meta.url)))
  await page.click('button:has-text("Add source")')
  await page.waitForSelector('text=characters', { timeout: 8000 }).then(() => check(true, `${name}: knowledge source read`), () => check(false, `${name}: knowledge source read`))
  await page.click('button:has-text("Write the knowledge page"), button:has-text("Learn again")')
  await page.waitForSelector('text=From your sources', { timeout: 8000 }).then(() => check(true, `${name}: knowledge page written`), () => check(false, `${name}: knowledge page written`))
  const kscroll = await page.evaluate(() => document.documentElement.scrollWidth)
  check(kscroll <= vp.width + 1, `${name}: knowledge page no sideways scroll (${kscroll}px)`)
  await shot(page, `${name}-knowledge`)
  // Conversation page: newest email first, fold one, fold all (R113). Looks for a conversation with 2+ emails.
  {
    const g = await page.evaluate(async () => { for (const x of (await (await fetch('/api/search?q=re')).json()).results || []) { const d = await (await fetch('/api/threads/' + x.gmail_thread_id)).json(); if (d.messages.length > 1) return x.gmail_thread_id } return 't-ovl-arden' })
    const m = await page.evaluate(async (id) => (await (await fetch('/api/threads/' + id)).json()).messages, g)
    await page.goto(BASE + '/#/thread/' + g); await page.waitForSelector('#thread-messages .msgfold')
    const fold = page.locator('#thread-messages .msgfold'); const texts = page.locator('#thread-messages .txt'); const n = m.length
    check(n > 1 && await fold.count() === n && (await texts.first().textContent()) === (m[n - 1].body_text || m[n - 1].snippet) && m[n - 1].internal_ms >= m[0].internal_ms, `${name}: conversation newest first (${n} emails)`)
    check((await page.locator('#thread-messages .item > .meta', { hasText: 'From: ' }).count()) === n, `${name}: every open email shows From`)
    await fold.first().click(); check(await texts.count() === n - 1, `${name}: one email folds`)
    if (n > 1) { await page.click('button:has-text("Fold all")'); check(await texts.count() === 0, `${name}: Fold all`); await shot(page, `${name}-thread-folded`)
      const w = await page.evaluate(() => document.documentElement.scrollWidth); check(w <= vp.width + 1, `${name}: folded emails no sideways scroll (${w}px)`)
      await page.click('button:has-text("Unfold all")'); check(await texts.count() === n, `${name}: Unfold all`) }
  }
  // Formatted email (R128): own picture shown, web picture only on click, nothing runs, choice survives a reload.
  {
    // Own context (the breadcrumb of the main page stays clean). The browser reports a request the frame's CSP stopped as
    // failed 'csp': only the others went out.
    const cx = await browser.newContext({ viewport: vp }); const page = await cx.newPage(); page.on('pageerror', (e) => errors.push(e.message))
    const asked = []; let stopped = 0; const web = (r) => r.url().includes('img.haldensurgical.test')
    page.on('requestfailed', (r) => { if (web(r)) { if (r.failure()?.errorText === 'csp') stopped++; else asked.push(r.url()) } })
    page.on('requestfinished', (r) => { if (web(r)) asked.push(r.url()) })
    await page.route('https://img.haldensurgical.test/**', (r) => r.abort())
    await page.goto(BASE + '/#/thread/t-today-halden'); await page.waitForSelector('#thread-messages .msgfold')
    await page.click('#thread-messages .emailview button:has-text("Formatted")')
    const fr = page.frameLocator('#thread-messages .emailhtml iframe >> nth=0')
    await fr.locator('b:has-text("date")').waitFor({ timeout: 8000 }).then(() => check(true, `${name}: formatted email shown`), () => check(false, `${name}: formatted email shown`))
    check(await fr.locator('img[alt="chart"]').evaluate((i) => i.naturalWidth > 0).catch(() => false), `${name}: picture inside the email shown`)
    check(await fr.locator('a:has-text("Our plan")').getAttribute('target') === '_blank' && await fr.locator('a:has-text("bad link")').getAttribute('href') === null, `${name}: links open in a new tab, unsafe link removed`)
    check(asked.length === 0 && stopped > 0, `${name}: web pictures not loaded by themselves`)
    const tall = () => page.locator('#thread-messages .emailhtml iframe').first().evaluate((f) => f.offsetHeight)
    const h0 = await tall(); await fr.locator('summary').click(); await page.waitForTimeout(300)
    check(h0 > 60 && await tall() > h0 && await fr.locator('html').evaluate((e) => e.scrollHeight <= e.clientHeight), `${name}: formatted email fits its height`)
    await shot(page, `${name}-email-formatted`)
    await page.click('button:has-text("Show images (1)")'); await page.waitForTimeout(800)
    check(asked.length > 0, `${name}: Show images loads them`)
    check(!(await page.evaluate(() => window.hacked)), `${name}: nothing in the email runs`)
    await page.reload(); await page.waitForSelector('#thread-messages .emailhtml iframe', { timeout: 8000 }).then(() => check(true, `${name}: Formatted is remembered`), () => check(false, `${name}: Formatted is remembered`))
    const w = await page.evaluate(() => document.documentElement.scrollWidth); check(w <= vp.width + 1, `${name}: formatted email no sideways scroll (${w}px)`)
    // The same view on a Review card, then Gmail not answering
    await page.route('**/api/messages/*/formatted', (r) => r.fulfill({ json: { html: '<p>short</p>', remote: 0, missing: 0 } }))
    await page.goto(BASE + '/#/review'); await page.click('[aria-label="Date range"] button:has-text("Today")'); await page.click('button.rv-chev >> nth=0')
    await page.click('button:text-is("Show email") >> nth=0')
    await page.locator('.emailhtml').first().scrollIntoViewIfNeeded(); await page.waitForSelector('.emailhtml iframe', { timeout: 8000 }).then(() => check(true, `${name}: Review shows the formatted email`), () => check(false, `${name}: Review shows the formatted email`))
    await page.unroute('**/api/messages/*/formatted'); await page.route('**/api/messages/*/formatted', (r) => r.fulfill({ status: 502, json: { detail: 'Gmail did not answer.' } }))
    await page.goto(BASE + '/#/thread/t-today-halden'); await page.reload(); await page.waitForSelector('#thread-messages [role="alert"]', { timeout: 8000 }).catch(() => {})
    check(await page.locator('#thread-messages [role="alert"]').count() > 0 && await page.locator('#thread-messages .txt').count() > 0, `${name}: Gmail does not answer = the text stays`)
    await page.click('#thread-messages .emailview button:has-text("Text")'); check(await page.locator('#thread-messages iframe').count() === 0, `${name}: back to Text`)
    await cx.close()
  }
  // Conversation summary (D54): the email forwarded inside this one is shown (no API key in tests -> no written brief).
  await page.goto(BASE + '/#/thread/t-today-tomas'); await page.waitForSelector('.brief summary', { timeout: 8000 }).then(() => check(true, `${name}: conversation summary box`), () => check(false, `${name}: conversation summary box`))
  await page.click('.brief summary:has-text("Earlier emails")'); check(await page.isVisible('text=Budget is approved until December 18'), `${name}: forwarded email inside the conversation`)
  await shot(page, `${name}-brief`)
  // Summary marks (R176): a written summary (answered here, no Claude in tests) shows dates, money and names marked;
  // ✕ on an open item strikes it out, kept after a reload, ↺ brings it back.
  const BRIEF = '**/api/threads/t-today-tomas/brief'
  await page.route(BRIEF, (r) => r.fulfill({ json: { eligible: true, ai_ready: true, emails: 3, new_emails: 0, auto: false, can_ask: false,
    updated_at: '2026-12-06T18:31:00Z', related: [], earlier: [], names: ['Amita Shah'],
    brief: { status: 'Renewed in Nov 2026 at $21,690.', open_items: ['Confirm the list - Amita', 'Send the recording - Zohar'],
      facts: [], summary: [], timeline: [] } } }))
  await page.evaluate(() => localStorage.removeItem('om-done-thread-t-today-tomas'))
  await page.reload(); await page.waitForSelector('.brief .openitems', { timeout: 8000 }).catch(() => {})
  check(await page.locator('.brief .dchip', { hasText: 'Nov 2026' }).count() === 1, `${name}: summary date as a date label`)
  check(await page.locator('.brief .amt', { hasText: '$21,690' }).count() === 1, `${name}: summary money highlighted`)
  check(await page.locator('.brief .openitems .who', { hasText: 'Amita' }).count() === 1, `${name}: summary name highlighted`)
  await page.locator('.brief .openitems li').first().locator('.oi-x').click()
  check(await page.locator('.brief .openitems li.oi-done').count() === 1, `${name}: ✕ strikes out the open item`)
  await page.reload(); await page.waitForSelector('.brief .openitems', { timeout: 8000 }).catch(() => {})
  check(await page.locator('.brief .openitems li.oi-done').count() === 1, `${name}: struck-out item kept after reload`)
  await shot(page, `${name}-brief-marks`)
  await page.locator('.brief .openitems li.oi-done .oi-x').click()
  check(await page.locator('.brief .openitems li.oi-done').count() === 0, `${name}: ↺ brings the item back`)
  await page.unroute(BRIEF)
  // Star like in Gmail (R144), with a type (R147): ☆ opens the star types, Red bang goes to Gmail, Remove star takes it off.
  const exe = () => page.waitForResponse((r) => r.url().includes('/api/actions/execute'), { timeout: 8000 }).catch(() => {})
  await page.click('h1 [aria-label="Add a star"]'); await page.waitForSelector('.star-pick')
  await shot(page, `${name}-star-types`)
  check(await page.locator('.star-pick [role=menuitemradio]').count() === 11, `${name}: star menu has 11 types`)
  await Promise.all([exe(), page.click('.star-pick [aria-label="Red bang"]')])
  await page.waitForSelector('h1 .star-btn[aria-label="Red bang"]', { timeout: 8000 }).then(() => check(true, `${name}: star type added`), () => check(false, `${name}: star type added`))
  await page.reload(); await page.waitForSelector('h1 .star-btn[aria-label="Red bang"]', { timeout: 8000 }).then(() => check(true, `${name}: star type kept after reload`), () => check(false, `${name}: star type kept after reload`))
  await page.click('h1 .star-btn'); await page.waitForSelector('.star-pick')
  await Promise.all([exe(), page.click('.star-pick button:has-text("Remove star")')])
  await page.waitForSelector('h1 [aria-label="Add a star"]', { timeout: 8000 }).then(() => check(true, `${name}: star removed`), () => check(false, `${name}: star removed`))
  // ＋ Rule on a Review card (R140): From + Subject from this email -> P3 + Move to Handled, saved in My assistant
  await page.goto(BASE + '/#/review'); await page.waitForSelector('text=Support account for document review')
  await page.click('[aria-label="Date range"] button:has-text("Today")'); await page.click('button.rv-chev >> nth=0')
  await page.click('button:text-is("＋ Rule") >> nth=0')
  const rp = page.locator('[aria-label="New rule"]').first()
  await rp.locator('[aria-label="From"]').selectOption('any'); await rp.locator('[aria-label="Subject contains"]').fill('smoke rule ' + name + ' matches nothing'); await rp.locator('button:has-text("P3 Low")').click(); await rp.locator('[aria-label="Suggested action"]').selectOption('handled')
  check(await rp.locator('text=Suggest Move to 0. Handled').count() > 0, `${name}: rule says what it will do`)
  await rp.locator('button:has-text("Save rule")').click()
  await rp.locator('text=Saved: Mail subject has').waitFor({ timeout: 8000 }).then(() => check(true, `${name}: rule saved from the card`), () => check(false, `${name}: rule saved from the card`))
  await page.goto(BASE + '/#/assistant'); await page.waitForSelector('text=Move to Handled', { timeout: 8000 }).then(() => check(true, `${name}: card rule in My assistant`), () => check(false, `${name}: card rule in My assistant`))
  await page.goto(BASE + '/#/review'); await page.waitForSelector('text=Support account for document review')
  for (const [route, text] of [['insights', 'Training records concern'], ['orgs', 'Halden Surgical'], ['people', 'Dana Whitlock'], ['tasks', 'New task'],
    ['playbook', 'Sender rules'], ['playbook?tab=style', 'Why you answer'], ['playbook?tab=guide', 'Suggested changes'], ['playbook?tab=marks', 'Versions and custom fields'], ['topics', 'What to look for'], ['settings', 'Handled label'], ['help', 'Your first day'], ['help/review', 'Approve and run'], ['releases', 'Release notes'], ['usage', 'Cost per day, by feature'], ['search?q=support%20account', 'Support account']]) {
    await page.goto(BASE + '/#/' + route); await page.waitForSelector(`text=${text}`, { timeout: 8000 }).then(() => check(true, `${name}: ${route}`), () => check(false, `${name}: ${route} shows "${text}"`))
    if (['insights', 'orgs'].includes(route)) await shot(page, `${name}-${route}`)
  }
  // Search by question (R238): Local reading shows chips + a free cost line; customer: autocompletes to the domain.
  {
    await page.goto(BASE + '/#/search?q=' + encodeURIComponent('emails from halden (customer) that talk about invoice'))
    await page.locator('button.pill', { hasText: /^Local$/ }).click()
    const ok = await page.waitForSelector('text=Customer: Halden Surgical', { timeout: 8000 }).then(() => true, () => false)
    check(ok && (await page.locator('.search-cost').textContent()).includes('read locally'), `${name}: search reads a question locally, cost line`)
    await page.locator('button.pill', { hasText: /^Off$/ }).click()
    if (await page.locator('#gq').isVisible()) {
      await page.fill('#gq', 'customer:hald'); const hit = await page.waitForSelector('#gq-list button', { timeout: 5000 }).then(() => true, () => false)
      if (hit) await page.keyboard.press('Enter')
      check(hit && (await page.inputValue('#gq')).startsWith('customer:haldensurgical.test'), `${name}: customer: autocompletes to the domain`)
      await page.fill('#gq', '')
    }
  }
  // Company name, logo and website (D56): letter until there is a logo; a typed name and website are kept.
  {
    await page.goto(BASE + '/#/orgs'); await page.waitForSelector('.orgcell'); const row = page.locator('tr', { hasText: 'haldensurgical.test' })
    check(await row.locator('.orglogo.none').textContent() === 'H' && await row.locator('text=Halden Surgical').count() > 0, `${name}: company letter, name and domain`)
    await row.locator('button.subj').click(); await page.waitForSelector('#orgsite')
    await page.fill('#orgsite', 'halden.example'); await page.locator('#orgsite').blur(); await page.waitForSelector('a[href="https://halden.example"]')
    await page.fill('#orgsite', 'javascript:alert(1)'); await page.locator('#orgsite').blur(); await page.waitForSelector('text=Not a web address')
    await page.goto(BASE + '/#/orgs'); check(await page.waitForSelector('a[href="https://halden.example"]', { timeout: 8000 }).then(() => true, () => false), `${name}: typed website kept, bad one refused`)
    await page.evaluate(async () => { const o = (await (await fetch('/api/orgs')).json()).find((x) => x.website); await fetch('/api/orgs/' + o.id, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: '{"website":""}' }) })
  }
  if (name === 'desktop') {
    await page.goto(BASE + '/#/help'); const hm = await page.locator('.helpmenu').boundingBox(); const sd = await page.locator('nav.side').boundingBox()
    check(hm && sd && hm.x - (sd.x + sd.width) < 40, `${name}: Help menu starts next to the side menu`)
  }
  // Side menu Prospects (R184): the company list starts on Prospects only.
  await page.goto(BASE + '/#/prospects'); await page.waitForSelector('button.subj:has-text("Brightwater Diagnostics")')
  check(await page.locator('button.pill.on', { hasText: 'Prospects' }).count() === 1 && await page.locator('button.subj:has-text("Halden Surgical")').count() === 0, `${name}: Prospects menu shows only prospects`)
  // R233: a prospect's page marks Prospects in the menu; ✓ Now a customer, then ↩ Back to prospect.
  if (name === 'desktop') {
    await page.click('button.subj:has-text("Brightwater Diagnostics")'); await page.waitForSelector('button:has-text("Now a customer")')
    check(await page.locator('nav.side button.nav.on', { hasText: 'Prospects' }).count() === 1, `${name}: prospect page marks Prospects in the menu`)
    await page.click('button:has-text("Now a customer")'); await page.waitForSelector('button:has-text("Back to prospect")')
    check(await page.locator('nav.side button.nav.on', { hasText: 'Customers' }).count() === 1, `${name}: Now a customer marks Customers`)
    await page.click('button:has-text("Back to prospect")'); await page.waitForSelector('button:has-text("Now a customer")')
  }
  // Own company types: "works like" has no default, so Add waits for a choice; then rename from Types… and delete.
  await page.goto(BASE + '/#/orgs'); await page.waitForSelector('button.subj:has-text("Halden Surgical")')
  await page.locator('select[aria-label="Type of Halden Surgical"]').first().selectOption('+new')
  await page.fill('[aria-label="New type name"]', 'Distributor ' + name)
  const addType = page.locator('form:has([aria-label="New type name"]) button:has-text("Add")')
  check(await addType.isDisabled(), `${name}: a new type needs a "works like" choice`)
  await page.locator('form:has([aria-label="New type name"]) select').selectOption('customer'); await addType.click()
  await page.waitForSelector(`button.pill:has-text("Distributor ${name}")`, { timeout: 8000 }).then(() => check(true, `${name}: own company type added`), () => check(false, `${name}: own company type added`))
  await page.waitForSelector(`text=marked as Distributor ${name}`, { timeout: 8000 }).catch(() => {})
  await page.click(`button.pill:has-text("Distributor ${name}")`); check(await page.isVisible('button.subj:has-text("Halden Surgical")'), `${name}: own type filters the list`)
  // Rename a type… from the Type list, with Types… open: its box follows, and leaving it never puts the old name back.
  await page.click('button.pill:has-text("Types…")'); await page.waitForSelector(`[aria-label="Name of Distributor ${name}"]`)
  const rename = async (to) => { await page.locator('select[aria-label="Type of Halden Surgical"]').first().selectOption('+rename'); await page.fill('[aria-label="New name"]', to); await page.click('form:has([aria-label="New name"]) button:has-text("Rename")') }
  await rename('Reseller ' + name)
  await page.waitForSelector(`[aria-label="Name of Reseller ${name}"]`, { timeout: 8000 }).then(() => check(true, `${name}: type renamed from the Type list`), () => check(false, `${name}: type renamed from the Type list`))
  const box = page.locator(`[aria-label="Name of Reseller ${name}"]`)
  check(await box.inputValue() === 'Reseller ' + name, `${name}: Types… shows the new name`)
  await box.focus(); await box.blur(); await page.waitForTimeout(500)
  check(await page.isVisible(`button.pill:has-text("Reseller ${name}")`), `${name}: leaving the Types… box keeps the new name`)
  await page.evaluate((n) => fetch('/api/org-types', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ label: 'Taken ' + n, base_kind: 'vendor' }) }), name)
  await rename('taken ' + name)
  await page.waitForSelector('form:has([aria-label="New name"]) >> text=already exists', { timeout: 8000 }).then(() => check(true, `${name}: a taken name is refused`), () => check(false, `${name}: a taken name is refused`))
  await page.keyboard.press('Escape'); check(await page.locator('[aria-label="New name"]').count() === 0, `${name}: Esc closes Rename`)
  await box.fill('taken ' + name); await box.blur(); await page.waitForTimeout(800)
  check(await box.inputValue() === 'Reseller ' + name, `${name}: a refused name in Types… goes back`)
  await page.evaluate(async (n) => { for (const t of await (await fetch('/api/org-types')).json()) if (t.label === 'Taken ' + n) await fetch('/api/org-types/' + t.id, { method: 'DELETE' }) }, name)
  page.once('dialog', (d) => d.accept())
  await page.locator('.item', { has: page.locator(`[aria-label="Name of Reseller ${name}"]`) }).locator('button:has-text("Delete")').click()
  await page.waitForSelector(`[aria-label="Name of Reseller ${name}"]`, { state: 'detached', timeout: 8000 }).then(() => check(true, `${name}: own type deleted`), () => check(false, `${name}: own type deleted`))
  // Suggested company types: your instruction suggests a type, ✕ turns it down and it stays away. Nothing is marked.
  if (name === 'desktop') {
    const putInstr = (text) => page.evaluate((t) => fetch('/api/orgs-sort/instructions', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: t }) }).then((r) => r.ok), text)
    const doms = await page.evaluate(async () => (await (await fetch('/api/orgs?kind=unknown')).json()).flatMap((o) => (o.domains || '').split(',').filter(Boolean)))
    await putInstr(doms.map((d) => d + ' is a partner').join(String.fromCharCode(10)))
    const dom = await page.evaluate(async () => (await (await fetch('/api/orgs?kind=suggested')).json()).find((o) => o.suggestion.source === 'you')?.domains.split(',')[0] || 'none')
    await page.goto(BASE + '/#/insights'); await page.goto(BASE + '/#/orgs'); await page.click('button.pill:has-text("To check")')
    await page.waitForSelector('text=Your instruction', { timeout: 8000 }).then(() => check(true, `${name}: your instruction suggests a company type`), () => check(false, `${name}: your instruction suggests a company type`))
    const no = page.locator('tr', { hasText: dom }).locator('[aria-label^="Dismiss suggestion"]')
    await no.click(); await no.waitFor({ state: 'detached', timeout: 8000 }).catch(() => {}); await page.reload(); await page.waitForSelector('button.pill:has-text("To check")')
    const left = await page.evaluate(async (d) => (await (await fetch('/api/orgs?kind=suggested')).json()).some((o) => (o.domains || '').includes(d)), dom)
    check(!left, `${name}: a type turned down stays away`); await putInstr('')
  }
  // Home: the first page. Today / This week, critical tasks, reminders, important emails; move one, take it off, undo.
  const boxFor = (t) => page.locator('section.card', { has: page.locator('h2', { hasText: t }) })
  await page.evaluate((n) => fetch('/api/tasks', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: 'Smoke critical ' + n, priority: 'P1', due_date: '2026-11-01' }) }), name)
  await page.goto(BASE + '/#/home'); await page.waitForSelector('text=Important emails', { timeout: 8000 })
  await page.click('[aria-label="Show"] button:has-text("Today")')
  await page.waitForSelector('text=Your reply time', { timeout: 8000 }); await page.waitForSelector('svg[aria-label^="Mail per day"]', { timeout: 10000 }).catch(() => {})
  check(await page.locator('.homescores .kpi').count() === 8, `${name}: Home has 8 scorecards`)
  check(await page.locator('.homecharts:not(.momcharts) .chart').count() === 2 && await page.locator('.homecharts .hbars').count() >= 1, `${name}: Home charts`)
  // Momentum (R228): two charts by default, ＋ Add chart adds one, × takes it away
  await page.waitForSelector('svg[aria-label^="Open items"]', { timeout: 10000 }).catch(() => {})
  const mom = page.locator('#home-momentum'); const m0 = await mom.locator('.chart').count()
  check(m0 === 2, `${name}: Momentum shows 2 charts (${m0})`)
  await mom.locator('text=＋ Add chart').click(); await mom.locator('button:has-text("Backlog per week")').click()
  check(await mom.locator('.chart').count() === 3, `${name}: Add chart adds Backlog per week`)
  await mom.locator('[aria-label="Remove Backlog per week"]').click()
  check(await mom.locator('.chart').count() === 2, `${name}: × removes the chart`)
  check((await page.locator('.homecharts').first().boundingBox()).y < (await page.locator('#home-tasks').boundingBox()).y, `${name}: charts come before the lists`)
  await page.locator('svg[aria-label^="Mail per day"] g.col').last().hover({ force: true }); check(await page.isVisible('text=/Sat, Nov 28: \\d+ received/'), `${name}: pointing at a day shows its numbers`)
  check(await boxFor('Critical tasks').locator('text=Smoke critical ' + name).isVisible(), `${name}: Home shows the critical task`)
  check(await page.isVisible('text=Overdue'), `${name}: Home marks overdue`)
  const em = boxFor('Important emails').locator('.homerow'); const n0 = await em.count()
  check(n0 > 0, `${name}: Home lists important emails (${n0})`)
  const hw = await page.evaluate(() => document.documentElement.scrollWidth); check(hw <= vp.width + 1, `${name}: Home no sideways scroll (${hw}px)`)
  await shot(page, `${name}-home`)
  await em.first().locator('button:has-text("Remove")').click(); await page.waitForFunction((n) => document.querySelectorAll('section.card:nth-of-type(3) .homerow').length < n, n0, { timeout: 5000 }).catch(() => {})
  check(await em.count() === n0 - 1, `${name}: Remove takes the email off Home`)
  await page.click('button:has-text("Undo")'); await page.locator('button:has-text("Undo")').waitFor({ state: 'detached' }); check(await em.count() === n0, `${name}: Undo brings it back`)
  await page.click('[aria-label="Show"] button:has-text("This week")'); await page.reload()
  await page.waitForSelector('[aria-label="Show"] button.on:has-text("This week")', { timeout: 8000 }).then(() => check(true, `${name}: Home remembers the view`), () => check(false, `${name}: Home remembers the view`))
  await boxFor('Critical tasks').locator('.homerow', { hasText: 'Smoke critical ' + name }).locator('button:has-text("Done")').click()
  await boxFor('Critical tasks').locator('text=Smoke critical ' + name).waitFor({ state: 'detached', timeout: 5000 }).then(() => check(true, `${name}: Done closes the task`), () => check(false, `${name}: Done closes the task`))
  await page.goto(BASE + '/#/thread/t-today-tomas'); const pl = page.locator('[aria-label="Show on Home"]'); await pl.locator('button:has-text("Today")').click()
  await pl.locator('button.on:has-text("Today")').waitFor({ timeout: 5000 }).then(() => check(true, `${name}: a conversation is put on Home`), () => check(false, `${name}: a conversation is put on Home`))
  await pl.locator('button:has-text("Today")').click()
  // Reply all: the Cc box shows who already gets Cc and one can be removed (R224). Stops at the Send box, Back.
  { await page.goto(BASE + '/#/thread/t-today-kestrel'); await page.locator('label:has-text("Reply all") input').check()
    await page.click('button:has-text("Change To / Cc")'); await page.waitForSelector('#add-cc')
    const cc = page.locator('.recip-row', { has: page.locator('#add-cc') })
    const has = await cc.locator('.recip', { hasText: 'rami@orcanos.test' }).count() === 1
    check(has, `${name}: Reply all: the Cc box shows the current Cc`)
    if (has) {
      await cc.locator('.recip', { hasText: 'rami@orcanos.test' }).locator('button').click()
      await page.fill('#draft', 'Smoke: cc removed'); await page.click('button:has-text("Send…")'); const sm = page.locator('.modal', { hasText: 'Send this email?' })
      await sm.waitFor({ timeout: 4000 }).catch(() => {})
      const line = async (id) => (await sm.locator(id).count()) ? await sm.locator(id).innerText() : ''
      check(await sm.count() === 1 && !(await line('#send-to') + await line('#send-cc')).includes('rami@orcanos.test'), `${name}: Reply all: a removed Cc does not get it`)
      if (await sm.count()) await sm.locator('button:has-text("Back")').click()
    } }
  // Reply: Add To / Add Cc (R68, R100). Stops at the preview; no draft is saved.
  await page.goto(BASE + '/#/people'); await page.goto(BASE + '/#/thread/t-today-tomas'); await page.click('button:has-text("Change To / Cc")'); await page.waitForSelector('#add-to')
  const rcp = (id) => page.locator('.recip-row', { has: page.locator(id) }); const opts = page.locator('.recips [role="option"]')
  const seen = (ok, what) => ok.then(() => check(true, `${name}: ${what}`), () => check(false, `${name}: ${what}`))
  await page.click('#add-to'); await page.keyboard.type('@'); await seen(opts.first().waitFor({ timeout: 4000 }), 'Add To: @ alone lists people')
  await page.fill('#add-to', 'kai'); await seen(opts.filter({ hasText: 'Kai Morgan' }).first().waitFor({ timeout: 4000 }), 'Add To: completes a name')
  await page.fill('#add-to', 'dana'); await page.keyboard.press('Enter') // faster than the search: must not take Kai
  await seen(rcp('#add-to').locator('.recip', { hasText: 'dana.w@' }).waitFor({ timeout: 4000 }), 'Add To: fast Enter takes the name typed')
  check(await rcp('#add-to').locator('.recip', { hasText: 'kai' }).count() === 0, `${name}: Add To: never the previous search`)
  // Change To (R124): the sender can be removed; an empty To blocks everything; the text and the send box follow.
  { const was = rcp('#add-to').locator('.recip').first(); const sender = (await was.innerText()).replace('×', '').trim()
    await was.locator('button').click(); check(!(await rcp('#add-to').innerText()).includes(sender), `${name}: To: the sender can be removed`)
    check(/^Hi,/.test(await page.inputValue('#draft')), `${name}: To: the greeting drops the removed sender`)
    await page.click('button:has-text("Send…")'); const bx = page.locator('.modal', { hasText: 'Send this email?' })
    await seen(bx.locator('.warnbox', { hasText: 'will not get this' }).waitFor({ timeout: 4000 }), 'Send says the sender will not get it')
    check((await bx.locator('#send-to').innerText()).includes('dana.w@') && !(await bx.locator('#send-to').innerText()).includes(sender), `${name}: To: Send goes only to the new person`)
    await bx.locator('button:has-text("Back")').click()
    await rcp('#add-to').locator('.recip button').click(); check(await page.locator('button:has-text("Send…")').isDisabled(), `${name}: To: empty blocks Send`)
    for (const e of [sender, 'dana.w@haldensurgical.test']) { await page.fill('#add-to', e); await page.keyboard.press(',') } }
  // Email groups (R125): save the list, type its name, pick it: only the missing addresses are added; edit; delete.
  { const gb = page.locator('[role="dialog"][aria-label="Email groups"]'); const to = rcp('#add-to'); const G = 'Smoke team ' + name
    await to.locator('button:has-text("Save as group")').click(); await gb.locator('#grp-name').fill(G); await page.locator('#grp-emails').fill('not an address')
    await gb.locator('button:has-text("Save group")').click(); await seen(gb.locator('.err', { hasText: 'is not added' }).waitFor({ timeout: 4000 }), 'Group: text that is no address is not lost')
    await page.fill('#grp-emails', 'smoke.group@example.test'); await gb.locator('button:has-text("Save group")').click()
    await seen(gb.waitFor({ state: 'detached', timeout: 4000 }), 'Group: saved from To')
    const n = await to.locator('.recip').count(); await to.locator('.recip', { hasText: 'dana.w@' }).locator('button').click()
    await page.fill('#add-to', 'smoke t'); await seen(opts.filter({ hasText: G }).first().waitFor({ timeout: 4000 }), 'Group: offered by name')
    await page.keyboard.press('Enter'); await seen(to.locator('.recip', { hasText: 'smoke.group@' }).waitFor({ timeout: 4000 }), 'Group: picking it adds its addresses')
    check(await to.locator('.recip').count() === n + 1, `${name}: Group: nobody is added twice`)
    await to.locator('.recip', { hasText: 'smoke.group@' }).locator('button').click()
    await to.locator('button:text-is("Groups")').click(); await gb.locator(`[aria-label="Edit ${G}"]`).click(); await gb.locator('#grp-name').fill(G + ' 2')
    await gb.locator('button:has-text("Save group")').click(); await seen(gb.locator(`[aria-label="Edit ${G} 2"]`).waitFor({ timeout: 4000 }), 'Group: renamed')
    await gb.locator(`[aria-label="Delete ${G} 2"]`).click(); await gb.locator('button:has-text("Delete it?")').click()
    await seen(gb.locator('text=No groups yet').waitFor({ timeout: 4000 }), 'Group: deleted'); await gb.locator('button:has-text("Close")').click() }
  await page.fill('#add-cc', 'not an address'); await page.keyboard.press('Enter'); await page.waitForTimeout(800)
  check(await page.inputValue('#add-cc') === 'not an address', `${name}: Add Cc keeps text it cannot add`)
  await page.fill('#add-cc', 'smoke.cc@example.test'); await page.keyboard.press(',')
  await page.click('button:has-text("Save as Gmail draft")'); const rm = page.locator('.modal', { hasText: 'Save this draft in Gmail?' })
  await seen(rm.locator('text=/dana\.w@.*smoke\.cc@example\.test/').waitFor({ timeout: 4000 }), 'draft preview lists the added people')
  if (await rm.count()) await rm.locator('button:has-text("Back")').click()
  // Send (D70): the box lists everyone and the text; Back sends nothing. The approve call is blocked, then run on desktop only.
  { let approved = 0; await page.route('**/api/send/approve', (r) => { approved++; return r.abort() })
    await page.fill('#draft', 'Smoke: exact text'); await page.click('button:has-text("Send…")'); const sm = page.locator('.modal', { hasText: 'Send this email?' })
    await seen(sm.locator('#send-cc', { hasText: 'smoke.cc@example.test' }).waitFor({ timeout: 4000 }), 'Send lists Cc')
    check(/dana\.w@/.test(await sm.locator('#send-to').innerText()) && (await sm.locator('#send-body').innerText()).startsWith('Smoke: exact text'), `${name}: Send shows To and the exact text`)
    check(await sm.evaluate((m) => m.scrollWidth <= m.clientWidth + 1), `${name}: Send box fits`); await shot(page, `${name}-send`)
    await sm.locator('button:has-text("Back")').click(); check(approved === 0, `${name}: Back sends nothing`)
    await page.click('button:has-text("Send…")'); await sm.locator('button:has-text("Send now")').click()
    await seen(page.locator('.err', { hasText: 'Look in Gmail Sent' }).waitFor({ timeout: 4000 }), 'no answer says: look in Gmail Sent')
    check(approved === 1 && await page.inputValue('#draft') === 'Smoke: exact text', `${name}: one call, the text is kept`)
    await page.unroute('**/api/send/approve')
    if (name === 'desktop') { await page.click('button:has-text("Send…")')
      // Move to Handled (R120): not ticked by default; ticked, the Inbox emails move only after the send.
      const mv = sm.locator('#send-handled'); await seen(mv.waitFor({ timeout: 4000 }), 'Send offers Move to Handled')
      check(!await mv.isChecked(), 'Move to Handled is not ticked the first time'); await mv.check()
      await sm.locator('button:has-text("Back")').click(); await page.click('button:has-text("Send…")'); await mv.waitFor()
      check(await mv.isChecked(), 'Move to Handled keeps the last choice (ticked)'); await mv.uncheck()
      await sm.locator('button:has-text("Back")').click(); await page.click('button:has-text("Send…")'); await mv.waitFor()
      check(!await mv.isChecked(), 'Move to Handled keeps the last choice (not ticked)'); await mv.check()
      const order = []; page.on('request', (r) => { const m = /\/api\/(send\/approve|actions\/execute)/.exec(r.url()); if (m) order.push(m[1]) })
      await sm.locator('button:has-text("Send now")').click()
      await seen(page.locator('.ok', { hasText: 'Sent to' }).waitFor({ timeout: 5000 }), 'Send now sends and says to whom')
      await seen(page.locator('.ok', { hasText: 'Moved to 0. Handled' }).waitFor({ timeout: 5000 }), 'the conversation moved to Handled after the send')
      check(order.join() === 'send/approve,actions/execute', 'sent first, then moved')
      await seen(page.locator('#thread-messages', { hasText: 'Smoke: exact text' }).waitFor({ timeout: 5000 }), 'the sent email shows in the conversation') }
    await page.goto(BASE + '/#/settings'); await seen(page.locator('#set-sending').waitFor({ timeout: 4000 }), 'Settings has Send email') }
  // Search by meaning: mode pill + Settings card.
  await page.goto(BASE + '/#/search?q=support%20account'); await page.click('button.pill:has-text("By meaning")')
  await page.waitForSelector('text=similar meaning', { timeout: 8000 }).then(() => check(true, `${name}: search by meaning`), () => check(false, `${name}: search by meaning`))
  const byDate = page.waitForResponse((r) => r.url().includes('sort=date'), { timeout: 8000 })
  await page.click('button.pill:has-text("Newest first")')
  await byDate.then(() => check(true, `${name}: search newest first`), () => check(false, `${name}: search newest first`))
  await page.click('button.pill:has-text("Best match")')
  await page.goto(BASE + '/#/settings'); await page.waitForSelector('text=Emails learned', { timeout: 8000 }).then(() => check(true, `${name}: meaning search settings`), () => check(false, `${name}: meaning search settings`))
  // Claude models (D87): Haiku recommended for card summaries, Sonnet for the conversation brief, a hint under each
  check(await page.locator('#set-models select[aria-label="Review card summaries"] option:checked').textContent() === 'Haiku 5.5 (recommended)'
    && await page.locator('#set-models select[aria-label="Conversation brief"] option:checked').textContent() === 'Sonnet 5.5 (recommended)'
    && await page.isVisible('#set-models >> text=Your biggest cost on Opus'), `${name}: Claude models: defaults + hints`)
  await page.hover('[data-hint="models"] .hint-i')
  check(await page.isVisible('#set-models .hint-card >> text=Cheapest first'), `${name}: Claude models hint`)
  // People dashboard: charts, cache + Refresh, scorecards, reports; person page edits.
  await page.goto(BASE + '/#/peoplestats'); await page.waitForSelector('text=Where most interaction is', { timeout: 10000 })
    .then(() => check(true, `${name}: people dashboard charts`), () => check(false, `${name}: people dashboard charts`))
  check(await page.isVisible('text=Meridian Orthopedics'), `${name}: busiest company listed`)
  await page.click('button:has-text("Refresh")'); await page.waitForSelector('text=/Already up to date|Rebuilt|Recounted/', { timeout: 10000 })
    .then(() => check(true, `${name}: dashboard smart refresh`), () => check(false, `${name}: dashboard smart refresh`))
  const pscroll = await page.evaluate(() => document.documentElement.scrollWidth)
  check(pscroll <= vp.width + 1, `${name}: dashboard no sideways scroll (${pscroll}px)`)
  await shot(page, `${name}-peoplestats`)
  // Scan earlier mail (live only): fake the responses so the demo shows the shading and the queued state; nothing is scanned.
  let asked = null
  const statsRoute = async (r) => { const x = await r.fetch(); const d = await x.json(); d.scanned_from = d.monthly.length > 1 ? d.monthly[d.monthly.length - 1].month + '-01' : '2099-01-01'; await r.fulfill({ response: x, json: d }) }
  const syncRoute = async (r) => { if (r.request().method() === 'POST') { asked = r.request().postDataJSON().from; return r.fulfill({ json: { running: true, trigger: 'auto', queued_from: asked, gmail_connected: true } }) }
    return asked ? r.fulfill({ json: { running: true, trigger: 'auto', queued_from: asked, gmail_connected: true } }) : r.continue() }
  await page.route('**/api/people/stats?*', statsRoute); await page.route('**/api/sync', syncRoute)
  await page.reload(); await page.waitForSelector('text=Not scanned', { timeout: 10000 })
    .then(() => check(true, `${name}: months before the scan are marked`), () => check(false, `${name}: months before the scan are marked`))
  await page.click('button:has-text("Scan earlier mail")'); await page.click('button:has-text("Start (read-only)")')
  await page.waitForSelector('text=Queued: starts by itself', { timeout: 10000 })
    .then(() => check(!!asked, `${name}: scan earlier mail is queued`), () => check(false, `${name}: scan earlier mail is queued`))
  await shot(page, `${name}-scan-earlier`)
  await page.unroute('**/api/people/stats?*', statsRoute); await page.unroute('**/api/sync', syncRoute)
  await page.reload(); await page.waitForSelector('text=Where most interaction is')
  await page.click('button[role="tab"]:has-text("Scorecards")'); await page.waitForSelector('text=Score 0–100')
  await shot(page, `${name}-scorecards`)
  await page.click('button[role="tab"]:has-text("Reports")'); await page.waitForSelector('text=Going cold')
    .then(() => check(true, `${name}: people reports`), () => check(false, `${name}: people reports`))
  await page.goto(BASE + '/#/people'); await page.waitForSelector('button.subj:has-text("Kai Morgan")')
  // R189: status and a note right on the People grid
  check(await page.isVisible('select[aria-label="Status of Kai Morgan"]') && await page.isVisible('select[aria-label="Status"]'), `${name}: People grid status + filter`)
  check(await page.locator('button[aria-label$="note on Kai Morgan"]').count() === 1, `${name}: People grid note button`)
  await page.click('button.subj:has-text("Kai Morgan")')
  // R180: the person opens on Overview (contact card + what to know), everything else in tabs
  await page.waitForSelector('[aria-label="Contact details"]', { timeout: 10000 })
    .then(() => check(true, `${name}: person opens on the contact card`), () => check(false, `${name}: person opens on the contact card`))
  check(await page.isVisible('[aria-label="Contact details"] a[href^="mailto:"]'), `${name}: contact card lists the email`)
  check(await page.locator('[role="tablist"][aria-label="Person"] [role="tab"]').count() === 6, `${name}: six person tabs (external)`)
  await shot(page, `${name}-person-overview`)
  // R213: Links in mail box with a 30 days / All time switch
  {
    const lk = page.locator('[aria-label="Links in mail"]')
    check(await lk.waitFor({ timeout: 8000 }).then(() => true, () => false), `${name}: Links in mail on the person page`)
    await lk.getByRole('button', { name: 'All time' }).click()
    check(await lk.getByRole('button', { name: 'All time', pressed: true }).count() === 1, `${name}: Links in mail switches to All time`)
  }
  // R195: Key facts & links: a pasted link moves to the link box, the description is the link text; remove again
  {
    const kf = page.locator('[aria-label="Key facts and links"]')
    check(await kf.waitFor({ timeout: 8000 }).then(() => true, () => false), `${name}: Key facts & links on the person page`)
    await kf.getByRole('button', { name: /Add/ }).click()
    await kf.getByLabel('Fact, or what the link is').fill(`Portal ${name}: https://portal.smoke.test/${name}`)
    check(await kf.getByLabel('Link (optional)').inputValue() === `https://portal.smoke.test/${name}`, `${name}: pasted link moves to the link box`)
    await kf.getByRole('button', { name: /^Add$/ }).click()
    const a = kf.locator(`a[href="https://portal.smoke.test/${name}"]`, { hasText: `Portal ${name}` })
    check(await a.waitFor({ timeout: 5000 }).then(() => true, () => false), `${name}: kept link shows its description`)
    await kf.getByRole('button', { name: `Remove: Portal ${name}` }).click()
    check(await kf.getByRole('button', { name: 'Undo' }).waitFor({ timeout: 5000 }).then(() => true, () => false) && !(await a.count()), `${name}: key fact removed, with Undo`)
    // R197: money, dates and standards / submissions are marked in a key fact
    await kf.getByRole('button', { name: /Add/ }).click()
    await kf.getByLabel('Fact, or what the link is').fill(`ISO 13485 and 510(k) submission by March, $2,083 ${name}`)
    await kf.getByRole('button', { name: /^Add$/ }).click()
    const row = kf.locator('.kf-row', { hasText: `$2,083 ${name}` })
    check(await row.waitFor({ timeout: 5000 }).then(() => true, () => false)
      && await row.locator('.reg', { hasText: 'ISO 13485' }).count() === 1 && await row.locator('.reg', { hasText: '510(k)' }).count() === 1
      && await row.locator('.dchip', { hasText: 'March' }).count() === 1 && await row.locator('.amt').count() === 1, `${name}: key fact marks standards, dates, money`)
    await kf.getByRole('button', { name: /^Remove: ISO 13485/ }).click()
    // R202: phone and street address marked, the address with a Google Maps icon
    await kf.getByRole('button', { name: /Add/ }).click()
    await kf.getByLabel('Fact, or what the link is').fill(`Dealer ${name} at 440 Route 46, Totowa, NJ 07512. Phone 973-256-1200.`)
    await kf.getByRole('button', { name: /^Add$/ }).click()
    const ad = kf.locator('.kf-row', { hasText: `Dealer ${name}` })
    check(await ad.waitFor({ timeout: 5000 }).then(() => true, () => false)
      && await ad.locator('.ci-addr', { hasText: '440 Route 46, Totowa, NJ 07512' }).count() === 1
      && await ad.locator('.ci-map[href^="https://www.google.com/maps/search/"]').count() === 1
      && await ad.locator('a.ci-phone[href="tel:9732561200"]').count() === 1, `${name}: key fact marks address (map icon) and phone`)
    await kf.getByRole('button', { name: new RegExp(`^Remove: Dealer ${name}`) }).click()
  }
  await page.click('[role="tab"]:has-text("Edit")')
  await page.waitForSelector('text=Email addresses'); await page.fill('#f-role', 'CFO ' + name); await page.press('#f-role', 'Tab')
  await page.selectOption('#f-cat', 'contractor'); await page.waitForSelector('text=/Contractor · External/')
    .then(() => check(true, `${name}: person edits saved`), () => check(false, `${name}: person edits saved`))
  check(await page.isVisible('#f-li'), `${name}: LinkedIn field`)
  await page.fill('#f-li', 'linkedin.com/in/kai-morgan'); await page.press('#f-li', 'Tab')
  await page.waitForSelector('a:has-text("Open profile")[href="https://www.linkedin.com/in/kai-morgan"]')
    .then(() => check(true, `${name}: LinkedIn link saved`), () => check(false, `${name}: LinkedIn link saved`))
  await shot(page, `${name}-person`)
  await page.click('[role="tab"]:has-text("Web profile")')
  check(await page.isVisible('button:has-text("Write profile")'), `${name}: Write profile on the Web profile tab`)
  await page.goto(BASE + '/#/people'); await page.click('button:has-text("Profiles")'); await page.waitForSelector('text=Write one profile on a person page first')
    .then(() => check(true, `${name}: batch profiles wait for a known cost`), () => check(false, `${name}: batch profiles wait for a known cost`))
  check(await page.isDisabled('button:has-text("profiles"):has-text("Write")'), `${name}: batch button off until then`)
  await page.waitForSelector('a.litag', { timeout: 10000 }).then(() => check(true, `${name}: LinkedIn badge in the list`), () => check(false, `${name}: LinkedIn badge in the list`))
  // Back + breadcrumb (D57): Back is always the previous screen, as it was left; the breadcrumb is the path taken.
  const nav = await browser.newPage({ viewport: vp }); nav.on('pageerror', (e) => errors.push('nav: ' + e.message))
  const here = (t) => nav.locator('.crumbs .here', { hasText: t }).waitFor({ timeout: 8000 }).then(() => true, () => false)
  const backTo = async (t, what) => { await nav.click('.backbtn'); check(await here(t), `${name}: Back ${what}`) }
  await nav.goto(BASE + '/'); check(await here('Home') && await nav.isDisabled('.backbtn'), `${name}: first screen has nothing to go back to`)
  await nav.goto(BASE + '/#/insights'); await here('Insights'); await nav.click('button[role="tab"]:has-text("People")')
  await nav.goto(BASE + '/#/people'); await here('People'); await nav.fill('input[aria-label*="earch"], .content input.inp >> nth=0', 'Kai')
  await nav.click('button.subj:has-text("Kai Morgan")'); check(await here('Kai Morgan'), `${name}: breadcrumb names the person`)
  await nav.locator('.content .lnk').filter({ hasText: /./ }).first().waitFor()
  const org = nav.locator('.content .meta .lnk').first(); const orgName = (await org.innerText()).trim(); await org.click()
  check(await here(orgName), `${name}: breadcrumb names the company (${orgName})`)
  await shot(nav, `${name}-breadcrumb`)
  const bw = await nav.evaluate(() => document.documentElement.scrollWidth); check(bw <= vp.width + 1, `${name}: breadcrumb no sideways scroll (${bw}px)`)
  await backTo('Kai Morgan', 'from the company goes to the person, not to Customers')
  await nav.reload(); check(await here('Kai Morgan') && await nav.isEnabled('.backbtn'), `${name}: the path survives a reload`)
  await nav.goForward(); check(await here(orgName), `${name}: browser Forward follows the path`)
  await nav.goBack(); check(await here('Kai Morgan'), `${name}: browser Back and the breadcrumb agree`)
  if (await nav.isVisible('.crumbmore button')) await nav.click('.crumbmore button')
  await nav.click('.crumbs li:has-text("Insights") button')
  check(await here('Insights') && await nav.locator('.crumbs li button:not([aria-label])').count() >= 1, `${name}: a breadcrumb step goes back to it`)
  // State and scroll come back: filter typed on People, tab on Insights, place on the page.
  await nav.click('button[role="tab"]:has-text("People")').catch(() => {})
  await nav.waitForFunction(() => document.documentElement.scrollHeight > window.innerHeight + 60, null, { timeout: 5000 }).catch(() => {})
  await nav.evaluate(() => window.scrollTo(0, 60)); const y0 = await nav.evaluate(() => window.scrollY)
  await nav.goto(BASE + '/#/people'); await here('People'); await nav.fill('.content input.inp >> nth=0', 'Kai')
  await nav.click('button.subj:has-text("Kai Morgan")'); await here('Kai Morgan')
  await backTo('People', 'to a list'); check(await nav.locator('.content input.inp').first().inputValue() === 'Kai', `${name}: the list comes back with its filter`)
  await backTo('Insights', 'twice'); await nav.waitForSelector('button[role="tab"][aria-selected="true"]:has-text("People")', { timeout: 8000 })
    .then(() => check(true, `${name}: the tab comes back`), () => check(false, `${name}: the tab comes back`))
  await nav.waitForTimeout(400); const y1 = await nav.evaluate(() => window.scrollY); check(Math.abs(y1 - y0) < 3, `${name}: the place on the page comes back (${y0} → ${y1})`)
  // Typed on a conversation, then Back; never carried over to another conversation.
  await nav.goto(BASE + '/#/thread/t-today-tomas'); await nav.waitForSelector('textarea'); const ta = nav.locator('textarea').first(); await ta.fill('Smoke typed text')
  await nav.goto(BASE + '/#/settings'); await here('Settings'); await nav.click('.backbtn'); await nav.waitForSelector('textarea')
  check(await nav.locator('textarea').first().inputValue() === 'Smoke typed text', `${name}: text typed on a conversation comes back`)
  // Rename: an open box never carries over to the next topic, and only the topic on screen is renamed.
  const ren = await browser.newPage({ viewport: vp }); await ren.goto(BASE + '/#/topics'); await ren.waitForSelector('.crumbs')
  await ren.evaluate(async () => { for (const title of ['Rename one', 'Rename two']) await fetch('/api/topics/learn', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title, query: '', use_ai: false }) }) })
  await ren.goto(BASE + '/#/topic/rename-one'); await ren.click('h1 button:has-text("Rename")'); await ren.fill('#tname', 'Typed on one')
  await ren.evaluate(() => { location.hash = '#/topic/rename-two' }); await ren.waitForSelector('#tname, h1:has-text("Rename two")', { timeout: 8000 }); await ren.waitForTimeout(800)
  check(await ren.locator('#tname').count() === 0, `${name}: an open Rename box does not carry over to another topic`)
  if (await ren.locator('#tname').count() === 0) await ren.click('h1 button:has-text("Rename")')
  await ren.fill('#tname', 'Rename two new'); await ren.press('#tname', 'Enter'); await ren.waitForSelector('h1:has-text("Rename two new")')
  const names = await ren.evaluate(async () => { const r = await (await fetch('/api/topics')).json(); return (r.topics || r).map((t) => t.title) })
  check(names.includes('Rename one') && names.includes('Rename two new') && !names.includes('Rename two'), `${name}: rename changes only that topic`)
  await ren.evaluate(async () => { for (const k of ['rename-one', 'rename-two-new']) await fetch('/api/topics/' + k, { method: 'DELETE' }) })
  await ren.close()
  // A deleted topic is never a step to go back to.
  await nav.evaluate(() => fetch('/api/topics/learn', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: 'Smoke back', query: '', threads: ['t-today-tomas'] }) }))
  await nav.goto(BASE + '/#/topic/smoke-back'); check(await here('Smoke back'), `${name}: breadcrumb names the topic`)
  nav.on('dialog', (x) => x.accept()); await nav.click('button.danger:has-text("Delete topic") >> nth=0'); check(await here('Topics'), `${name}: delete leads to Topics`)
  await nav.click('.backbtn'); await nav.waitForSelector('textarea'); check(nav.url().includes('/thread/'), `${name}: Back skips the deleted topic`)
  await nav.close()
  check(errors.length === 0, `${name}: no page errors ${errors.join(' | ')}`)
  await page.close()
}

// Topic page like a company page (R201, R204): tabs, Ask the AI (fields + questions), Key facts, ＋ Add task, wizard
{ const p = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  const tid = await p.goto(BASE + '/#/topics').then(() => p.evaluate(async () => {
    const r = await (await fetch('/api/topics/learn', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: 'Smoke lease', query: '', threads: ['t-today-tomas'], use_ai: false }) })).json()
    await fetch('/api/topics/smoke-lease', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ brief_md: '# Smoke lease' }) })
    return r.topic.id }))
  // a saved brief with an answer to a field and to a question (as Learn again would write it)
  await p.evaluate(async () => fetch('/api/topics/smoke-lease', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ instructions: 'Car type\nWho do I call?' }) }))
  await p.goto(BASE + '/#/topic/smoke-lease'); await p.waitForSelector('.tabbar[aria-label="Topic sections"]')
  const tabs = await p.locator('.tabbar[aria-label="Topic sections"] [role=tab]').allTextContents()
  check(['Summary', 'Conversations', 'People', 'Tasks', 'AI wizard', 'Full brief'].every((x) => tabs.some((t) => t.startsWith(x))), 'Topic page has its tabs')
  check(await p.locator('.ins-list li', { hasText: 'Car type' }).count() === 1, 'Topic Ask the AI lists the saved lines')
  check(await p.locator('[aria-label="Key facts and links"]').count() === 1, 'Topic Summary has Key facts & links')
  await p.click('[aria-label="Ask the AI"] button:has-text("Change")'); await p.fill('#tins', 'Car type\nLease end\nWho do I call?')
  await Promise.all([p.waitForResponse((r) => r.url().includes('/api/topics/smoke-lease') && r.request().method() === 'PUT' && r.ok()), p.click('[aria-label="Ask the AI"] button:has-text("Save")')])
  check(await p.locator('.ins-list li').count() === 3, 'Topic Ask the AI saves the lines')
  // ＋ Add task on the topic
  await p.click('[role=tab]:has-text("Tasks")'); await p.click('button:has-text("＋ Add task")')
  await p.fill(`#tt${tid}`, 'Smoke call the dealer'); await p.click('form button:has-text("Add")')
  check(await p.waitForSelector('text=Smoke call the dealer', { timeout: 8000 }).then(() => true, () => false), 'Topic ＋ Add task adds a task on the topic')
  // AI wizard: ＋ New prompt is on the list
  await p.click('[role=tab]:has-text("AI wizard")')
  await p.waitForSelector('#wp, button:has-text("Analyse with AI")')      // open by default while there is no result
  if (!(await p.locator('#wp').count())) await p.click('button:has-text("Analyse with AI")')
  await p.waitForSelector('#wp')
  check(await p.locator('#wp option', { hasText: 'New prompt' }).count() === 1, 'AI wizard offers ＋ New prompt')
  // A wizard result: 📌 on its lines, Pick key facts (no key in tests = the lines of the result), Keep → Key facts
  await p.evaluate(async () => {
    const t = await (await fetch('/api/topics/smoke-lease')).json()
    await fetch('/api/topics/smoke-lease/analyze', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: 'x', body: 'x' }) }).catch(() => {})
    return t.id })
  const hasResult = await p.reload().then(() => p.click('[role=tab]:has-text("AI wizard")')).then(() => p.locator('button:has-text("Pick key facts")').count())
  if (hasResult) {
    await p.click('button:has-text("Pick key facts") >> nth=0'); await p.waitForSelector('[aria-label="Pick key facts"] input[type=checkbox], [aria-label="Pick key facts"] .meta')
    check(await p.locator('[aria-label="Pick key facts"]').count() === 1, 'AI wizard result opens Pick key facts')
    await p.click('[aria-label="Pick key facts"] button:has-text("Cancel")')
  }
  await p.evaluate(async () => { const t = await (await fetch('/api/topics/smoke-lease')).json()
    for (const k of t.tasks) await fetch('/api/tasks/' + k.id, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status: 'Canceled' }) })
    await fetch('/api/topics/smoke-lease', { method: 'DELETE' }) })
  await p.close() }
// The action picked on a Review card survives a refresh (R136)
{ const p = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  await p.goto(BASE + '/#/review'); await p.waitForSelector('text=Support account for document review')
  const s = p.locator('.card', { hasText: 'Support account for document review' }).first().locator('select[aria-label="Action"]')
  const before = await s.inputValue()
  for (const v of ['trash', before]) {
    await Promise.all([p.waitForResponse((r) => r.url().includes('/api/review/choice') && r.ok()), s.selectOption(v)])
    await p.reload(); await p.waitForSelector('text=Support account for document review')
    check(await s.inputValue() === v, 'Review keeps the picked action after a refresh: ' + v) }
  await p.close() }
// Select for Handled: a card whose task is Done gets Move to Handled and a tick, nothing saved or run here (R153)
{ const p = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  let gid = null
  await p.route('**/api/review?*', async (r) => {
    const d = await (await r.fetch()).json(); const i = d.items.find((x) => x.disposition !== 'handled') || d.items[0]
    gid = i.gmail_thread_id; i.task = { id: 999999, status: 'Done', title: 'Smoke done task' }; i.choice = null
    return r.fulfill({ json: d }) })
  await p.route('**/api/review/choice', (r) => r.fulfill({ json: { ok: true } }))
  await p.goto(BASE + '/#/review'); await p.waitForSelector('button:has-text("Select for Handled")')
  check(await p.isVisible('text=1 conversation with a task marked Done'), 'Review counts conversations whose task is Done')
  await p.click('button.done-toggle')
  check(await p.locator('.done-list li', { hasText: 'Smoke done task' }).count() === 1, 'the Done line opens the list of those conversations (R221)')
  await p.click('button.done-toggle')
  check(await p.locator('.done-list').count() === 0, 'a second click closes the list')
  await p.click('button:has-text("Select for Handled")')
  check(await p.isVisible('text=/Review 1 actions/'), 'Select for Handled ticks the done-task card')
  const c = p.locator('.card', { has: p.locator('.tag', { hasText: 'Task ✓ Done' }) }).first()
  check(await c.locator('select[aria-label="Action"]').inputValue() === 'handled', 'Select for Handled sets Move to Handled (' + gid + ')')
  check(!(await p.isVisible('button:has-text("Select for Handled")')), 'the bar goes once they are all picked')
  await p.close() }
// Approve flow (desktop): trash the newsletter, see it in Activity.
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
await page.goto(BASE + '/#/review'); await page.waitForSelector('text=Webinar: 10 tips')
const card = page.locator('.card', { hasText: 'Webinar: 10 tips' })
check(!(await card.locator('text=Thread and context').isVisible()), 'Review card starts compact')
await card.locator('button.rv-chev').click()
check(await card.locator('text=Thread and context').isVisible(), 'expanding a Review card shows the details')
// Keep latest only opens the same check box, without ticking; nothing runs before approval (R112)
await page.click('button:has-text("Keep latest only")')
await page.waitForSelector('text=Check before anything changes')
check(await page.isVisible('text=/Newest stays in Inbox/'), 'Keep latest only shows what moves before anything changes')
await page.click('.modal button:has-text("Close")')
// Select all ticks every shown card; the bottom bar counts them; a second click clears them (R53)
const allBox = page.locator('input[aria-label="Select all on this page"]')
const nCards = await page.locator('.card input[type=checkbox]').count()
await allBox.check()
check(await page.isVisible(`text=/Review ${nCards} actions/`), `Select all ticks all ${nCards} cards`)
await allBox.uncheck()
check(!(await page.isVisible('text=/Review \\d+ actions/')), 'Select all again clears the selection')
await card.locator('input[type=checkbox]').check()
await page.click('text=/Review 1 actions/')
await page.waitForSelector('text=Check before anything changes')
check(await page.isVisible('text=recoverable for 30 days'), 'preview lists the exact Trash target')
await shot(page, 'desktop-preview')
// Approve and run does not make the user wait: the box closes at once, the rest goes on in the background (R137)
let letRun; const held = new Promise((ok) => { letRun = ok })
await page.route('**/api/actions/execute', async (r) => { await held; await r.continue() })
await page.click('text=Approve and run'); await page.waitForSelector('text=/Running 1 action/')
check(!(await page.isVisible('text=Check before anything changes')) && !(await page.isVisible('.card:has-text("Webinar: 10 tips")')), 'Approve closes the box and hides the card while it runs')
const other = page.locator('.card input[type=checkbox]').first(); await other.check()
letRun(); await page.waitForSelector('text=/Done: 1 of 1/'); await page.unroute('**/api/actions/execute')
check(await other.isChecked(), 'ticks made meanwhile stay'); await other.uncheck()
check(!(await page.isVisible('text=Webinar: 10 tips')), 'trashed conversation left the Review list')
await page.goto(BASE + '/#/activity'); await page.waitForSelector('text=Webinar: 10 tips')
check(true, 'Activity shows the approved change')
// Edit the AI draft in the check box; the edit survives Back and is what gets approved (R110). Nothing is run here.
{
  const ed = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  let sent = null
  await ed.route('**/api/actions/execute', (r) => { sent = r.request().postDataJSON(); return r.fulfill({ status: 403, json: { detail: 'stopped by the test' } }) })
  await ed.goto(BASE + '/#/review'); await ed.waitForSelector('.card select[aria-label="Action"]')
  const dc = ed.locator('.card', { has: ed.locator('select[aria-label="Action"]') }).first()
  await dc.locator('select[aria-label="Action"]').selectOption('reply'); await dc.locator('input[type=checkbox]').check()
  await ed.click('text=/Review 1 actions/')
  const box = ed.locator('.modal textarea'); await box.waitFor()
  await box.fill(''); check(await ed.locator('.modal button:has-text("Approve and run")').isDisabled(), 'an empty draft cannot be approved')
  await box.fill('My edited reply'); await ed.click('.modal button:has-text("Back")'); await ed.click('text=/Review 1 actions/'); await box.waitFor()
  check(await box.inputValue() === 'My edited reply', 'an edited draft survives Back')
  await shot(ed, 'desktop-edit-draft')
  await ed.setViewportSize({ width: 390, height: 844 })
  check(await ed.evaluate(() => { const m = document.querySelector('.modal'); return m.scrollWidth <= m.clientWidth + 1 }), 'draft editor fits a phone')
  await ed.setViewportSize({ width: 1440, height: 900 })
  await box.fill('Final words'); await ed.click('text=Approve and run'); await ed.waitForSelector('[role=alertdialog]:has-text("stopped by the test")')
  await shot(ed, 'desktop-action-problem')
  await ed.click('[role=alertdialog] button:has-text("Close")')
  check(!(await ed.isVisible('[role=alertdialog]')), 'a problem opens a window, and Close closes it')
  await dc.locator('input[type=checkbox]').check(); await ed.click('text=/Review 1 actions/'); await box.waitFor()
  check(await box.inputValue() === 'Final words', 'the draft of a failed run is kept')
  await ed.click('.modal button:has-text("Back")')
  // A problem shows on any screen
  let go1; const wait1 = new Promise((ok) => { go1 = ok })
  await ed.unroute('**/api/actions/execute')
  await ed.route('**/api/actions/execute', async (r) => { await wait1; await r.fulfill({ status: 403, json: { detail: 'stopped later' } }) })
  await ed.click('text=/Review 1 actions/'); await box.waitFor(); await box.fill('Final words'); await ed.click('text=Approve and run')
  await ed.evaluate(() => { window.location.hash = '/settings' }); await ed.waitForSelector('text=Handled label'); go1()
  await ed.waitForSelector('[role=alertdialog]:has-text("stopped later")'); check(true, 'a problem shows on any screen')
  check(Object.values(sent?.bodies || {}).join() === 'Final words', 'the edited text is what is approved')
  await ed.close()
}
// Draft reply on a card: Reply all + Add people, and Send and move to Handled instead of a draft (one Send now per email)
{
  const sp = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  const calls = { write: null, preview: null, send: null, batch: 0 }
  await sp.route('**/api/drafts/write', async (r) => { calls.write = r.request().postDataJSON(); await r.continue() })
  await sp.route('**/api/send/preview', async (r) => { calls.preview = r.request().postDataJSON(); await r.continue() })
  await sp.route('**/api/send/approve', (r) => { calls.send = r.request().postDataJSON(); return r.fulfill({ json: { status: 'sent', to: ['them@x.test'], cc: [] } }) })
  await sp.route('**/api/actions/execute', (r) => { calls.batch++; return r.fulfill({ json: { items: [{ result: 'done' }] } }) })
  await sp.goto(BASE + '/#/review'); await sp.waitForSelector('.card select[aria-label="Action"]')
  const can = await sp.evaluate(async () => (await (await fetch('/api/status')).json()).gmail_can_send)
  const sc = sp.locator('.card', { has: sp.locator('select[aria-label="Action"]') }).first()
  await sc.locator('select[aria-label="Action"]').selectOption('reply'); await sc.locator('input[type=checkbox]').first().check()
  await sc.locator('label:has-text("Reply all") input').check()
  await sc.locator('button:has-text("Add people")').click()
  check(await sc.locator('label:has-text("Add To")').isVisible() && await sc.locator('label:has-text("Add Cc")').isVisible(), 'Draft reply card: Reply all and Add To / Add Cc')
  await sc.locator('input[id^=rcc]').fill('extra.person@x.test'); await sc.locator('input[id^=rcc]').press('Enter')
  if (can) {
    await sc.locator('input[aria-label^="Send it:"]').check()
    await sp.click('text=/Review 1 actions/'); await sp.waitForSelector('.modal button:has-text("Send now")')
    check(calls.write?.reply_all === true && (calls.write?.extra_cc || []).includes('extra.person@x.test'), 'the AI reply is written for Reply all + the added Cc')
    check(calls.preview?.reply_all === true && (calls.preview?.extra_cc || []).includes('extra.person@x.test'), 'Send row: the server copy has the same people')
    check(!(await sp.isVisible('.modal button:has-text("Approve and run")')), 'a Send row is not in the batch (no Approve and run)')
    const mv = sp.locator('.modal input[aria-label^="Move to Handled after sending"]')
    check(await mv.isChecked(), 'Send row: Move to Handled after sending is ticked by default (R215)')
    await mv.uncheck(); check(await sp.locator('.modal .tag', { hasText: /^Send$/ }).count() === 1, 'Send row: unticked = Send only')
    await sp.click('.modal button:has-text("Send now")'); await sp.waitForSelector('.modal .ok:has-text("Sent to")')
    check(!!calls.send?.confirm_token, 'Send now sends that one email with its own token')
    check(calls.batch === 0 && await sp.locator('.modal .ok', { hasText: 'stays in the Inbox' }).count() === 1, 'Send row unticked: sent, nothing moved to Handled (R215)')
    await sp.evaluate(() => localStorage.removeItem('om-review-send-handled'))
  } else check(true, 'sending is off in this demo: no Send it box')
  await sp.close()
}
await page.goto(BASE + '/#/review'); await page.click('button[aria-label="Scan Gmail now"]')
await page.waitForSelector('text=/Updated just now/', { timeout: 15000 })
check(true, 'Scan now runs in the app and shows the last update')
check(await page.isVisible('.lights .dot.amber') && await page.isVisible('.lights .dot.red'), 'status lights: Gmail amber (demo), Claude red (no key)')
await page.click('.lights'); await page.waitForURL(/#\/settings/); check(true, 'status lights open Settings')

// Handle panel: priority flag, assign, kind of work remembered for similar emails.
await page.goto(BASE + '/#/review'); await page.waitForSelector('text=Support account for document review')
check(await page.locator('.P1.hi').first().waitFor({ timeout: 5000 }).then(() => true, () => false), 'P1 shows the high-priority flag')
const hc = page.locator('.card', { hasText: 'Support account for document review' }).first()
await hc.locator('button.rv-chev').click()
await hc.locator('input[list=wt-list]').fill('Support maintenance')
await hc.locator('input[list=people-list]').fill('Nancy, Nikunj')
await hc.locator('.handle button.btn', { hasText: 'Save' }).click()
await hc.locator('text=/Next email like this will suggest/').waitFor()
check(await hc.locator('.tag', { hasText: '→ Nancy, Nikunj' }).isVisible(), 'assigned owners show on the card')
await shot(page, 'desktop-handle')
// Mark as task: the tick survives a reload, and Open task opens that task in Tasks (D43).
await hc.locator('button:has-text("Mark as task")').click()
await hc.locator('button:has-text("Open task ✓")').waitFor()
await page.reload(); await page.waitForSelector('text=Support account for document review')
const hc2 = page.locator('.card', { hasText: 'Support account for document review' }).first()
check(await hc2.locator('.tag', { hasText: /^Task/ }).isVisible(), 'Review card keeps Task ✓ after a reload')
await hc2.locator('button.rv-chev').click(); await hc2.locator('button:has-text("Open task ✓")').click()
await page.waitForSelector('.card.sel').then(() => check(page.url().includes('#/tasks/'), 'Open task opens the task in Tasks'), () => check(false, 'Open task opens the task in Tasks'))
// Tasks → Coming up: the date found in mail (Calder onboarding Nov 30, 2 PM) + a reminder added by hand
// Gmail star icons wherever a conversation is listed (Star.jsx): every thread gets a red bang here
const starIds = (await page.evaluate(() => fetch('/api/reminders').then((r) => r.json()))).items.map((x) => x.gmail_thread_id).filter(Boolean)
await page.route('**/api/stars', (r) => r.fulfill({ json: Object.fromEntries(starIds.map((x) => [x, 'Red bang'])) }))
{ const c = page.locator('.card.sel')   // task note: add, kept after reload
  await c.getByRole('button', { name: /^(Add|Edit) note:/ }).first().click(); await c.getByLabel('Task note').fill('Smoke note\nsecond line'); await c.getByText('Save note').click()
  await c.locator('.task-note').waitFor()
  await c.getByLabel('Assign to').fill('Nancy'); await Promise.all([page.waitForResponse((r) => r.request().method() === 'PATCH'), c.getByLabel('Assign to').press('Enter')])
  await page.reload()
  await page.waitForSelector('.card.sel .task-note:has-text("Smoke note")').then(() => check(true, 'Task note is kept'), () => check(false, 'Task note is kept'))
  check(await c.getByLabel('Assign to').inputValue() === 'Nancy', 'Task details: Assign to is kept')
  await shot(page, 'task-details'); await c.getByText('Hide details').click()
  check(await c.getByText('Assigned to').isVisible(), 'Task card shows who it is assigned to') }
await page.goto(BASE + '/#/tasks/coming'); await page.reload(); await page.waitForSelector('text=/Meeting: Onboarding date/')
await page.locator('.card .star-ico[aria-label="Red bang"]').first().waitFor({ timeout: 8000 })
  .then(() => check(true, 'Coming up shows the Gmail star icon'), () => check(false, 'Coming up shows the Gmail star icon'))
await page.unroute('**/api/stars')
// Customers (last email), Activity, and the real address behind them. The first load fails: it is tried again by itself.
const orgGid = (await page.evaluate(() => fetch('/api/orgs').then((r) => r.json()))).find((o) => o.last_gid).last_gid
const actGid = (await page.evaluate(() => fetch('/api/activity').then((r) => r.json()))).find((a) => a.gmail_thread_id).gmail_thread_id
check((await page.evaluate(() => fetch('/api/stars').then((r) => r.status))) === 200, 'the star list answers')
let starCalls = 0
await page.route('**/api/stars', (r) => (starCalls++ ? r.fulfill({ json: { [orgGid]: 'Green check', [actGid]: 'Purple question' } }) : r.abort()))
await page.goto(BASE + '/#/orgs'); await page.reload()
for (const [where, label] of [['orgs', 'Green check'], ['activity', 'Purple question']]) {
  await page.goto(BASE + '/#/' + where)
  await page.locator(`td .star-ico[aria-label="${label}"]`).first().waitFor({ timeout: 15000 })
    .then(() => check(true, `${where}: Gmail star icon`), () => check(false, `${where}: Gmail star icon`))
}
check(starCalls > 1, 'star icons load again after a failed load')
// Customer tag (R168): a customer's conversation in Search shows 🏢 <customer>; a click opens the customer page + its summary
{
  const cm = await page.evaluate(() => fetch('/api/thread-customers').then((r) => r.json()))
  const [cGid, cList] = Object.entries(cm)[0] || []
  check(!!cGid, 'customer tags found in the demo mailbox')
  if (cGid) {
    const subj = await page.evaluate((g) => fetch('/api/threads/' + g).then((r) => r.json()).then((t) => t.subject || t.thread?.subject), cGid)
    await page.goto(BASE + '/#/search?q=' + encodeURIComponent(subj))
    const tag = page.locator(`.tag.cust:has-text("${cList[0].name}")`).first()
    const seen = await tag.waitFor({ timeout: 10000 }).then(() => true, () => false)
    check(seen, 'Search shows the customer tag')
    if (seen) {
      await tag.click(); await page.waitForURL('**/#/org/' + cList[0].id)
      check(await page.locator('[aria-label="Customer summary"]').first().waitFor({ timeout: 10000 }).then(() => true, () => false),
        'customer tag opens the customer page, with its Customer summary')
      // One page / Tabs switch (R180): Tabs shows one section at a time, remembered after a reload
      await page.getByRole('button', { name: /Tabs/ }).click()
      await page.getByRole('tab', { name: /^Emails/ }).click()
      check(await page.locator('[role=tabpanel] .cap', { hasText: 'Emails' }).waitFor({ timeout: 5000 }).then(() => true, () => false)
        && !(await page.locator('[role=tabpanel] .cap', { hasText: 'People' }).count()), 'company Tabs: Emails tab shows only the emails')
      // People tab is a table with a Role column, sortable by heading (R186)
      await page.getByRole('tab', { name: /^People/ }).click()
      check(await page.locator('[role=tabpanel] table.tbl th', { hasText: 'Role' }).waitFor({ timeout: 5000 }).then(() => true, () => false)
        && await page.locator('[role=tabpanel] table.tbl tbody tr').count() > 0, 'company People tab: a table with Role')
      await page.locator('[role=tabpanel] th button', { hasText: 'Name' }).click()
      check(await page.locator('[role=tabpanel] th[aria-sort="ascending"]', { hasText: 'Name' }).count() === 1, 'company People table sorts by Name')
      await page.getByRole('tab', { name: /^Emails/ }).click()
      await page.reload()
      check(await page.getByRole('tablist', { name: 'Company sections' }).waitFor({ timeout: 8000 }).then(() => true, () => false), 'company Tabs layout is remembered')
      await page.getByRole('button', { name: /One page/ }).click()
      check(await page.locator('.cap', { hasText: 'History' }).first().waitFor({ timeout: 5000 }).then(() => true, () => false), 'company One page shows everything again')
    }
  }
}
await page.unroute('**/api/stars')
await page.goto(BASE + '/#/tasks/coming'); await page.waitForSelector('text=/Meeting: Onboarding date/')
// Amount + card label on a Coming up card (charge added to the real response)
await page.route('**/api/reminders', async (r) => {
  if (r.request().method() !== 'GET') return r.continue()
  const j = await (await r.fetch()).json()
  j.items.forEach((x) => { x.charge = { kind: 'charge', amount: 190, currency: 'USD', card_last4: '4400', card_brand: 'Visa', note: 'balance is due' } })
  return r.fulfill({ json: j })
})
await page.reload(); await page.locator('.card .tag.charge', { hasText: '$190.00 · Visa …4400' }).first().waitFor({ timeout: 8000 })
  .then(() => check(true, 'Coming up shows the amount and the card'), () => check(false, 'Coming up shows the amount and the card'))
await page.unroute('**/api/reminders'); await page.reload(); await page.waitForSelector('text=/Meeting: Onboarding date/')
check(await page.isVisible('text=/Mon, Nov 30 · 2:00 PM/'), 'Coming up shows the found meeting with its date and time')
await page.locator('#rt').fill('Laptop delivery: be home'); await page.locator('input[aria-label=Date]').first().fill('2026-12-04')
await page.locator('input[aria-label="Until (optional)"]').fill('2026-12-08'); await page.locator('button:has-text("Add reminder")').click()
await page.waitForSelector('text=Laptop delivery: be home')
const rc = page.locator('.card', { hasText: 'Laptop delivery: be home' })
check(await rc.locator('text=/Fri, Dec 4 – Tue, Dec 8/').isVisible(), 'a reminder added by hand shows its date window')
await rc.locator('button:has-text("Make it a task")').click(); await rc.locator('button:has-text("Open task ✓")').waitFor()
check(true, 'Make it a task makes a task from the reminder')
const fc = page.locator('.card', { hasText: 'Meeting: Onboarding date' }).first()
check(await fc.locator('text=/^From /').isVisible(), 'a found reminder says who wrote the email')
await shot(page, 'desktop-coming-up')
await fc.locator('button:has-text("Open email")').click()
await page.waitForURL(/#\/thread\//).then(() => check(true, 'Open email opens the conversation'), () => check(false, 'Open email opens the conversation'))
await page.goto(BASE + '/#/playbook?tab=types'); await page.waitForSelector('text=Support maintenance')
check(true, 'Playbook lists the taught kind of work')
// Rules re-apply to saved mail (D42): the button runs a pass and shows what it changed
await page.goto(BASE + '/#/playbook?tab=rules'); await page.locator('button:has-text("Apply rules to saved mail")').click()
await page.waitForSelector('text=/Last pass: \\d+ to junk/', { timeout: 15000 }).then(() => check(true, 'Apply rules to saved mail shows the last pass'),
  () => check(false, 'Apply rules to saved mail shows the last pass'))
// Text rules (R199): Text contains + Only from, shown in the list with its sender, then removed
await page.locator('select[aria-label="Match on"]').selectOption('text')
await page.locator('input[aria-label="Pattern"]').fill('smoke-optout')
await page.locator('input[aria-label="Only from"]').fill('@smsbymail.test')
await page.locator('form button:has-text("Add rule")').click()
{
  const row = page.locator('tr', { hasText: 'smoke-optout' })
  await row.waitFor({ timeout: 8000 }).catch(() => {})
  check(await row.locator('text=from smsbymail.test').count() > 0, 'Text rule shows with its Only from sender')
  if (await row.count()) await row.locator('button:has-text("Delete")').click()
}
// Automatic VIP (013): the seeded customer rule, a rule said in plain words, and the reason on the VIP list
await page.goto(BASE + '/#/playbook?tab=vip'); await page.waitForSelector('text=Everyone at customer companies')
check(await page.isVisible('text=/Customer company \\(/'), 'VIP list says why: customer company')
await page.locator('#vip-words').fill('anyone at nordlys.test'); await page.locator('button:has-text("Understand")').click()
await page.waitForSelector('text=Everyone with an @nordlys.test address'); await page.locator('button.btn:has-text("Add") >> nth=0').click()
await page.waitForSelector('text=/\\d+ now VIP/', { timeout: 8000 }).then(() => check(true, 'a VIP rule in plain words marks people VIP'),
  () => check(false, 'a VIP rule in plain words marks people VIP'))
await shot(page, 'desktop-vip-rules')
// My assistant (017): an instruction in plain words is read as a rule, followed at once, and can be undone
await page.goto(BASE + '/#/assistant'); await page.waitForSelector('text=New instruction')
await page.locator('#as-new').fill('Mail from Nordlys: move to Handled')
await page.waitForSelector('text=/I read it as: When: from Nordlys Outreach/', { timeout: 8000 }).then(() => check(true, 'assistant shows how it reads the instruction'),
  () => check(false, 'assistant shows how it reads the instruction'))
await page.locator('button:has-text("Add and do it now")').click()
await page.waitForSelector('text=Suggested in Review: Move to Handled', { timeout: 10000 }).then(() => check(true, 'assistant follows the instruction (Gmail step waits in Review)'),
  () => check(false, 'assistant follows the instruction (Gmail step waits in Review)'))
await page.locator('#as-new').fill('Brightwater contacts are VIP'); await page.locator('button:has-text("Add and do it now")').click()
await page.waitForSelector('text=Marked VIP', { timeout: 10000 })
await page.locator('.item', { hasText: 'Marked VIP' }).locator('button:has-text("Undo")').click()
await page.waitForSelector('text=/· undone/', { timeout: 8000 }).then(() => check(true, 'assistant action can be undone'), () => check(false, 'assistant action can be undone'))
await shot(page, 'desktop-assistant')

// Insights: labels, comment, remove + restore, Handled list, Add to topic -> topic facts + AI wizard prompts.
await page.goto(BASE + '/#/insights'); await page.waitForSelector('text=Training records concern')
// Order by: Priority by default, dates run the right way, the choice survives a reload.
{
  const subjects = () => page.locator('.card .subj').allTextContents()
  const sortBtn = (l) => page.locator('[aria-label="Order"] button', { hasText: l })
  const dates = await page.evaluate(() => fetch('/api/insights').then((r) => r.json()).then((d) => d.overlooked.filter((x) => x.mark?.status !== 'removed').map((x) => [x.subject, x.last_ms])))
  check(await sortBtn('Priority').getAttribute('aria-pressed') === 'true', 'Insights: Priority is the default order')
  for (const [l, dir] of [['Newest', -1], ['Oldest', 1]]) {
    await sortBtn(l).click()
    const want = [...dates].sort((a, b) => dir * (a[1] - b[1])).map((x) => x[0])
    check(JSON.stringify((await subjects()).map((s) => s.trim())) === JSON.stringify(want.map((s) => s.trim())), `Insights: ${l} order`)
  }
  await page.reload(); await page.waitForSelector('text=Training records concern')
  check(await sortBtn('Oldest').getAttribute('aria-pressed') === 'true', 'Insights: the order is remembered after a reload')
  await sortBtn('Priority').click()
}
// Make a task: the card gets the tick, keeps it after a reload, and Open task opens it (R76).
{
  const free = page.locator('.card:has(button:text-is("Make a task"))').last()
  const subj = (await free.locator('.subj').textContent()).trim()
  const mine = () => page.locator('.card', { has: page.locator('.subj', { hasText: subj }) }).first()
  await free.locator('button:text-is("Make a task")').click()
  await mine().locator('.tag:text-matches("^Task")').waitFor()
  await page.reload(); await page.waitForSelector('text=Training records concern')
  check(await mine().locator('.tag:text-matches("^Task")').count() === 1, 'Insights: the card keeps its Task tick after a reload')
  await mine().locator('button:has-text("Open task ✓")').click(); await page.waitForSelector('.card.sel')
  check(/#\/tasks\/\d+/.test(page.url()), 'Insights: Open task opens the task')
  await page.goto(BASE + '/#/insights'); await page.waitForSelector('text=Training records concern')
}
const ins = page.locator('.card', { hasText: 'Training records concern' })
check(await ins.locator('.tag.glabel', { hasText: 'Inbox' }).count() === 1, 'insight card shows its Gmail label')
await ins.locator('button:has-text("Comment")').click()
// @ picks a person from People (Mention.jsx): Esc closes the list, Enter inserts "@Name <email>"
const box = ins.locator('textarea'); await box.pressSequentially('Ask @Dana')
const opt = ins.locator('.mention button', { hasText: 'Dana Whitlock' })
check(await opt.first().waitFor({ timeout: 8000 }).then(() => true, () => false), '@ in a comment lists matching people')
await shot(page, 'desktop-mention')
await box.press('Escape'); check(await ins.locator('.mention').count() === 0, 'Esc closes the @ list')
await box.fill(''); await box.pressSequentially('Ask @Dana'); await opt.first().waitFor({ timeout: 8000 }).catch(() => {}); await box.press('Enter')
check(/^Ask @Dana Whitlock <[^\s@]+@[^\s@]+> $/.test(await box.inputValue()), 'Enter inserts @Name <email>: ' + await box.inputValue())
await box.fill('Smoke: called Ines')
await ins.locator('button:has-text("Save comment")').click(); await page.waitForSelector('.note:has-text("Smoke: called Ines")')
check(true, 'comment saved on the insight')
await ins.locator('button:has-text("Remove")').click()
await page.waitForSelector('.card:not(.removed):has-text("Training records concern")', { state: 'detached' })
await page.click('button:has-text("Removed ·")'); await page.locator('.card.removed', { hasText: 'Training records concern' }).locator('button:has-text("Restore")').click()
await page.waitForSelector('.card:not(.removed):has-text("Training records concern")'); check(true, 'remove and restore an insight')
await page.click('button:has-text("Moved to Handled without a written reply")')
const opp = page.locator('.card', { hasText: 'Northbeam Capital' })
// Move to Handled: preview first, Cancel keeps the card, Approve and move takes it off the list (archived conversation).
{
  const ov = () => page.evaluate(() => fetch('/api/insights').then((r) => r.json()).then((d) => d.overlooked.map((x) => x.thread)))
  const subj = await page.evaluate(() => fetch('/api/insights').then((r) => r.json()).then((d) => d.overlooked.find((x) => x.thread === 't-ovl-arden').subject))
  const c = page.locator('.card:not(.removed)', { hasText: subj }).first()
  await c.locator('button:has-text("Move to Handled")').click(); await c.locator('button:has-text("Approve and move")').waitFor()
  await c.locator('button:has-text("Cancel")').click(); check((await ov()).includes('t-ovl-arden'), 'Move to Handled: Cancel changes nothing')
  await c.locator('button:has-text("Move to Handled")').click(); await c.locator('button:has-text("Approve and move")').click()
  await page.waitForSelector('text=Moved to 0. Handled:'); check(!(await ov()).includes('t-ovl-arden'), 'Move to Handled: approved card leaves Overlooked')
}
check(await opp.locator('.tag.glabel', { hasText: '0. Handled' }).count() === 1, 'handled mail is listed apart with its label')
await opp.locator('button:has-text("Add to topic")').click(); await page.click('.modal button:has-text("New topic")')
await page.fill('#at-t', 'Northbeam investment'); await page.click('.modal button:has-text("Create topic")')
await page.click('.toast.ok button:has-text("Northbeam investment")')
await page.click('[role=tab]:has-text("People")')        // the topic page has tabs (R201)
await page.waitForSelector('text=People involved'); check(await page.isVisible('text=Aubrey Lane'), 'topic fact sheet lists the people')
await page.click('[role=tab]:has-text("AI wizard")')
await page.waitForSelector('#wp, button:has-text("Analyse with AI")')
if (!(await page.locator('#wp').count())) await page.click('button:has-text("Analyse with AI")')
await page.waitForSelector('#wp'); check((await page.locator('#wp').innerText()).includes('Investment / M&A opportunity'), 'AI wizard offers the prompt list')
await shot(page, 'desktop-topic')
await page.click('[role=tab]:has-text("People")')
// People involved, one by one: Change -> hide, Show.
const prow = page.locator('tr', { hasText: 'Aubrey Lane' })
await prow.locator('button:has-text("Change")').click()
await page.waitForSelector('button:has-text("Take out their conversations (1)")'); check(true, 'topic person: Change opens the actions')
await page.click('button:has-text("Hide from this topic")'); await page.waitForSelector('text=Hidden from this topic')
check(await prow.count() === 0, 'topic person: hidden from the list')
await page.click('button:text-is("Show")'); await prow.waitFor(); check(true, 'topic person: Show brings them back')
await page.goto(BASE + '/#/topics?category=Business%20opportunity'); await page.waitForSelector('text=Northbeam investment')
check(true, 'topics list filters by category')
// Conversation: Add to topic stays on the email, several topics, listed in the side panel.
const gid = await page.evaluate(async () => (await (await fetch('/api/topics/northbeam-investment')).json()).facts.threads[0].gmail_thread_id)
await page.goto(BASE + '/#/thread/' + gid); await page.waitForSelector('#thread-topics:has-text("Northbeam investment")')
await page.click('#thread-topics button:has-text("Add to topic")')
await page.waitForSelector('.modal .item:has-text("Northbeam investment") >> text=Added'); check(true, 'topic it is already in shows Added')
// Remove from the dialog (R158): the row goes back to Add, the side panel drops the topic; Add puts it back.
await page.click('.modal .item:has-text("Northbeam investment") button:has-text("Remove")')
await page.waitForSelector('.modal .item:has-text("Northbeam investment") button:has-text("Add")')
await page.waitForSelector('#thread-topics .item:has-text("Northbeam investment")', { state: 'detached' }); check(true, 'Remove in Add to topic takes the conversation out')
await page.click('.modal .item:has-text("Northbeam investment") button:has-text("Add")')
await page.waitForSelector('.modal .item:has-text("Northbeam investment") >> text=Added'); check(true, 'Add after Remove puts it back')
await page.click('.modal button:has-text("New topic")'); await page.fill('#at-t', 'Smoke second topic'); await page.click('.modal button:has-text("Create topic")')
await page.locator('.modal').waitFor({ state: 'detached', timeout: 1000 }); check(true, 'Create topic closes the dialog at once')
await page.waitForSelector('#thread-topics .item:has-text("Smoke second topic") >> text=Take out')
check(page.url().includes('/thread/') && await page.locator('#thread-topics .item').count() === 2, 'add to topic stays on the email; two topics in the side panel')
await shot(page, 'desktop-thread-topics')
// New topic with the name of an existing one adds to it: its category and words stay (R77 fix).
await page.evaluate(() => fetch('/api/topics/smoke-second-topic', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ category: 'Legal', query: 'smokeword' }) }))
await page.click('#thread-topics button:has-text("Add to topic")'); await page.click('.modal button:has-text("New topic")')
await page.fill('#at-t', 'smoke second TOPIC'); await page.click('.modal button:has-text("Create topic")')
await page.waitForSelector('.toast:has-text("Creating")', { state: 'detached' }); await page.waitForSelector('.toast.ok')
const kept = await page.evaluate(async () => (await fetch('/api/topics/smoke-second-topic')).json())
check(kept.category === 'Legal' && kept.query === 'smokeword', 'New topic with an existing name keeps that topic (category, words)')
await page.click('#thread-topics [aria-label="Take out of Smoke second topic"]')
await page.waitForSelector('#thread-topics .item:has-text("Smoke second topic")', { state: 'detached' }); check(true, 'take out of a topic from the conversation')
// Create in the background (R123): a slow save does not block; a failure is a message that reopens the filled dialog.
{
  const learn = '**/api/topics/learn'
  const fill = async (t) => {
    await page.click('#thread-topics button:has-text("Add to topic")'); await page.click('.modal button:has-text("New topic")')
    await page.fill('#at-t', t); await page.selectOption('#at-c', 'Legal'); await page.fill('#at-w', 'smokewords'); await page.click('.modal button:has-text("Create topic")')
  }
  await page.route(learn, async (r) => { await new Promise((f) => setTimeout(f, 2500)); await r.fulfill({ status: 500, contentType: 'application/json', body: '{"detail":"smoke failure"}' }) })
  await fill('Smoke failing topic')
  await page.waitForSelector('.toast:has-text("Creating topic")'); await page.waitForSelector('#thread-topics .item:has-text("Smoke failing topic") >> text=Creating')
  check(await page.locator('.modal').count() === 0, 'background create: the dialog is gone while the topic is being saved')
  await page.goto(BASE + '/#/tasks'); await page.waitForSelector('.toast.err:has-text("smoke failure")'); check(true, 'background create: the failure shows on another screen')
  await page.reload(); await page.waitForSelector('.toast.err:has-text("smoke failure")'); check(true, 'background create: the failure message survives a reload')
  await shot(page, 'desktop-topic-failed')
  await page.click('.toast.err .toastbtn'); await page.waitForSelector('#at-t')
  check(await page.inputValue('#at-t') === 'Smoke failing topic' && await page.inputValue('#at-c') === 'Legal' && await page.inputValue('#at-w') === 'smokewords', 'background create: clicking the message reopens the filled dialog')
  await page.click('.modal button:has-text("Close")'); check(await page.locator('.toast.err').count() === 1, 'background create: closing the dialog keeps the message')
  await page.unroute(learn); await page.click('.toast.err .toastbtn'); await page.click('.modal button:has-text("Create topic")')
  await page.waitForSelector('.toast.ok:has-text("Smoke failing topic")'); check(await page.locator('.toast.err').count() === 0, 'background create: trying again works and clears the message')
  await page.goto(BASE + '/#/thread/' + gid); await page.waitForSelector('#thread-topics .item:has-text("Smoke failing topic")')
  await page.route('**/api/topics/brief', (r) => r.fulfill({ status: 502, contentType: 'application/json', body: '{"detail":"smoke brief"}' }))
  await fill('Smoke no brief'); await page.waitForSelector('.toast.warnbox:has-text("smoke brief")'); await page.unroute('**/api/topics/brief')
  await page.click('.toast.warnbox .toastbtn'); await page.waitForSelector('button:has-text("Learn again")')
  check(page.url().includes('/topic/smoke-no-brief'), 'background create: a failed brief opens the saved topic')
  await page.goto(BASE + '/#/thread/' + gid); await page.waitForSelector('#thread-topics')
}
// Review card: the topics of the conversation (R126); a click opens the topic.
{
  const rv = await browser.newPage({ viewport: { width: 1280, height: 900 } })
  await rv.goto(BASE + '/#/review'); await rv.waitForSelector('button.rv-chev')
  const g = await rv.evaluate(async () => { const id = (await (await fetch('/api/review?scope=backlog')).json()).items[0].gmail_thread_id
    await fetch('/api/topics/learn', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: 'Smoke card topic', query: '', threads: [id], use_ai: false }) }); return id })
  await rv.reload(); await rv.waitForSelector('button.rv-chev')
  await rv.click('.pill:has-text("All Inbox")'); await rv.click('.rv-side .tag.topic:has-text("Smoke card topic")')
  await rv.waitForSelector('h1:has-text("Smoke card topic")'); check(!!g && rv.url().includes('/topic/smoke-card-topic'), 'Review card shows its topic; a click opens it')
  // Added on the conversation in the app: the label is on the lists without a reload
  await rv.evaluate((id) => { location.hash = '#/thread/' + id }, g)
  await rv.click('#thread-topics button:has-text("Add to topic")'); await rv.click('.modal button:has-text("New topic")')
  await rv.fill('#at-t', 'Smoke list topic'); await rv.click('.modal button:has-text("Create topic")')
  await rv.waitForSelector('#thread-topics .item:has-text("Smoke list topic") >> text=Take out')
  const subj = await rv.evaluate(async (id) => (await (await fetch('/api/threads/' + id)).json()).thread.subject, g)
  for (const [w, h] of [['Review', '#/review'], ['Search', '#/search?q=' + encodeURIComponent(subj)]]) {
    await rv.evaluate((x) => { location.hash = x }, h)
    check(await rv.waitForSelector('.topic-tags .tag:has-text("Smoke list topic")', { timeout: 8000 }).then(() => true, () => false), `${w}: a topic added on the conversation shows in the list at once`)
  }
  await rv.evaluate(() => fetch('/api/topics/smoke-list-topic', { method: 'DELETE' }))
  await rv.evaluate(() => fetch('/api/topics/smoke-card-topic', { method: 'DELETE' })); await rv.close()
}
// A category of your own (R121): added while creating a topic, then offered on every category list.
await page.click('#thread-topics button:has-text("Add to topic")'); await page.click('.modal button:has-text("New topic")')
await page.fill('#at-t', 'Smoke GEO topic'); await page.selectOption('#at-c', '+new')
await page.fill('#at-c', 'vendor'); await page.press('#at-c', 'Enter')
check(await page.inputValue('select#at-c') === 'Vendor', 'new category: a name already there (other capitals) picks it')
await page.selectOption('#at-c', '+new'); await page.fill('#at-c', '  Smoke   marketing '); await page.press('#at-c', 'Enter')
check(await page.inputValue('select#at-c') === 'Smoke marketing', 'new category is added and chosen')
await page.click('.modal button:has-text("Create topic")')
await page.waitForSelector('#thread-topics .item:has-text("Smoke GEO topic"):has-text("Smoke marketing") >> text=Take out')
check(true, 'topic is created with the new category')
await page.goto(BASE + '/#/topics'); await page.waitForSelector('.pill:has-text("Smoke marketing")')
await page.selectOption('#tc', 'Smoke marketing'); check(true, 'Topics screen: new category on the filter and in the list')
await page.selectOption('#tc', '+new'); await page.fill('#tc', 'Smoke other'); await page.press('#tc', 'Enter')
check(await page.inputValue('select#tc') === 'Smoke other' && page.url().endsWith('#/topics'), 'Topics screen: Enter adds the category without creating the topic')
await page.goto(BASE + '/#/topic/northbeam-investment'); await page.waitForSelector('#tcat option[value="Smoke marketing"]', { state: 'attached' })
check(true, 'topic page: new category offered on another topic')
// Conversation side panel: Tasks (add, duplicate name, clear the date, tick done, the company's other open tasks).
{
  const g = 't-today-halden'
  const oid = await page.evaluate(async (g) => (await (await fetch('/api/threads/' + g)).json()).org.id, g)
  await page.evaluate((oid) => fetch('/api/tasks', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: 'Smoke company task', org_id: oid, due_date: '2026-01-02' }) }), oid)
  await page.goto(BASE + '/#/people'); await page.goto(BASE + '/#/thread/' + g); await page.waitForSelector('#thread-tasks')
  const add = async () => { await page.fill('[aria-label="Add a task"]', 'Smoke panel task'); await page.click('#thread-tasks form button') }
  const row = page.locator('#thread-tasks .item', { has: page.locator('[aria-label="Done: Smoke panel task"]') })
  await add(); await row.waitFor(); check(true, 'side panel: add a task')
  await page.locator('#thread-tasks form button:disabled').waitFor()
  await add(); await page.waitForSelector('#thread-tasks .err'); check(true, 'side panel: same name again is refused')
  await row.locator('[aria-label="Task due date"]').fill('2026-01-01'); await row.locator('text=Overdue').waitFor()
  await row.locator('[aria-label="Task due date"]').fill(''); await row.locator('text=Overdue').waitFor({ state: 'detached' }); check(true, 'side panel: due date set and cleared')
  await page.click('#thread-tasks summary'); const o = page.locator('#thread-tasks details .item', { hasText: 'Smoke company task' })
  check((await o.innerText()).includes('Overdue'), "side panel: the company's other open tasks")
  await row.locator('input[type=checkbox]').click(); await row.locator('[aria-label="Task status"]').waitFor({ state: 'detached' }); check(true, 'side panel: tick done')
  await shot(page, 'desktop-thread-tasks')
}
{ // Pearl scrollbar (R122)
  const p = await browser.newPage({ viewport: { width: 1440, height: 420 } }); p.on('pageerror', (e) => check(false, 'pearl: ' + e.message))
  await p.goto(BASE + '/#/review'); await p.waitForSelector('text=Support account for document review'); await p.waitForTimeout(600)
  const bar = p.locator('.pearl'); const r = await bar.boundingBox(); const now = () => bar.getAttribute('aria-valuenow').then(Number)
  check(!!r && (await now()) === 0, 'pearl: shown on a long page, 0 at the top')
  await p.mouse.click(r.x + 30, r.y + r.height - 4); await p.waitForTimeout(900)
  check((await now()) === 100, 'pearl: a click at the bottom goes to the end'); await p.screenshot({ path: SHOTS + 'desktop-pearl.png' })
  await p.mouse.move(r.x + 31, r.y + r.height - 30); await p.mouse.down(); await p.mouse.move(r.x + 31, r.y + 5, { steps: 8 }); await p.mouse.up(); await p.waitForTimeout(900)
  check((await now()) === 0, 'pearl: drag to the top')
  const want = await p.locator('.main [data-pearl]').count(); const k = p.locator('.pearl g:not(.pearl-bead) circle')
  check(want > 0 && (await k.count()) > 0, `pearl: knots for P1 (${want})`)
  const kb = await k.last().boundingBox(); await p.mouse.move(kb.x + kb.width / 2, kb.y + kb.height / 2); check(await p.isVisible('.pearl-tip'), 'pearl: knot names its conversation')
  await p.mouse.down(); await p.mouse.up(); await p.waitForTimeout(700)
  const t = await p.locator('.main [data-pearl]').last().boundingBox(); check(t.y > 0 && t.y < 420, 'pearl: a click on a knot shows it')
  const thumb = () => p.evaluate(() => getComputedStyle(document.querySelector('.side')).getPropertyValue('--bar'))
  await p.mouse.move(800, 300); const off = await thumb(); await p.mouse.move(100, 200); const over = await thumb()
  check(off !== over && /, 0\)/.test(off), `side menu scrollbar only with the mouse over it (${off} / ${over})`)
  await p.setViewportSize({ width: 600, height: 420 }); await p.waitForTimeout(300); check(!(await bar.isVisible()), 'pearl: not on a narrow screen'); await p.close()
}
{ // Send + Move to Handled on a Review card (R120). Sending and moving are answered by the test: nothing changes.
  const p = await browser.newPage({ viewport: { width: 1440, height: 900 } }); p.on('pageerror', (e) => check(false, 'send + move: ' + e.message))
  let calls = []; let newMail = false; let sentAs = 'sent'; let previews = 0; let exec = 'done'; let live = null
  await p.route('**/api/status', async (r) => { const x = await r.fetch(); r.fulfill({ response: x, json: { ...(await x.json()), ...(live || {}) } }) })
  await p.route('**/api/send/approve', (r) => { calls.push('send'); r.fulfill({ json: { id: 1, status: sentAs, detail: 'Not sent. Smoke.', to: ['x@example.test'], cc: [] } }) })
  await p.route('**/api/actions/preview', async (r) => { previews++; const x = await r.fetch(); const j = await x.json()
    if (newMail && previews > 1) j.items[0].targets.push('smoke-new'); r.fulfill({ response: x, json: j }) })
  await p.route('**/api/actions/execute', (r) => { calls.push('move'); exec === 'abort' ? r.abort() : r.fulfill({ json: { items: [{ result: exec, result_detail: 'Smoke detail' }] } }) })
  await p.goto(BASE + '/#/review'); await p.waitForSelector('button.rv-chev')
  const cards = p.locator('button.rv-chev'); const n = await cards.count(); await cards.first().click()
  await p.click('button:text-is("Reply") >> nth=0'); const box = p.locator('.replybox'); await box.waitFor()
  const modal = p.locator('.modal', { hasText: 'Send this email?' }); const tick = modal.locator('input[type=checkbox]')
  const send = async (on) => { calls = []; previews = 0; await box.locator('textarea').fill('Smoke move'); await box.locator('button:has-text("Send…")').click()
    await tick.waitFor({ timeout: 8000 }); if (on !== undefined) await tick.setChecked(on); await modal.locator('button:has-text("Send now")').click(); await modal.waitFor({ state: 'detached', timeout: 8000 }) }
  await send(false); check(calls.join() === 'send', 'send + move: not ticked = nothing moves')
  sentAs = 'refused'; await send(true); check(calls.join() === 'send', 'send + move: a refused send moves nothing'); sentAs = 'sent'
  newMail = true; await send(); await box.locator('.err', { hasText: 'a new email arrived' }).waitFor({ timeout: 4000 })
  check(calls.join() === 'send' && await box.locator('.ok', { hasText: 'Sent to' }).count() === 1, 'send + move: a new email stops the move, and it says the email was sent'); newMail = false
  exec = 'failed'; await send(); await box.locator('.err', { hasText: 'Smoke detail' }).waitFor({ timeout: 4000 }); check(true, 'send + move: says why the move failed')
  exec = 'abort'; await send(); await box.locator('.err', { hasText: 'Check the conversation in Gmail' }).waitFor({ timeout: 4000 }); check(true, 'send + move: no answer is not called "not moved"')
  await p.evaluate(() => window.scrollBy(0, 120)); const y0 = await p.evaluate(() => window.scrollY)
  exec = 'done'; await send(); await p.locator('#review-sent', { hasText: 'Moved to 0. Handled' }).waitFor({ timeout: 4000 })
  check(await cards.count() === n - 1 && calls.join() === 'send,move', 'send + move: the Review card leaves the list')
  const y1 = await p.evaluate(() => window.scrollY)
  check(y0 === 0 || y1 > 0, `send + move: the page stays where you were, no jump to the top (R225, ${y0} → ${y1})`)
  for (const [why, set] of [['Gmail changes not allowed', { gmail_can_write: false }], ['ALLOW switch off', { live_writes_allowed: false }], ['no Handled label', { handled_label_id: null }]]) {
    live = { mode: 'live', gmail_can_write: true, live_writes_allowed: true, handled_label_id: 'L', gmail_can_send: true, ...set }
    await p.goto('about:blank'); await p.goto(BASE + '/#/review'); await cards.first().click(); await p.click('button:text-is("Reply") >> nth=0'); await box.waitFor()
    calls = []; await box.locator('textarea').fill('Smoke off'); await box.locator('button:has-text("Send…")').click(); await tick.waitFor({ timeout: 8000 })
    check(await tick.isDisabled() && !await tick.isChecked(), `send + move: ${why} = greyed out, not ticked`)
    await modal.locator('button:has-text("Send now")').click(); await modal.waitFor({ state: 'detached' }); check(calls.join() === 'send', `send + move: ${why} = sent, not moved`)
  }
  await p.close()
}
{ // Already Replied (R133)
  for (const [w, h] of [[390, 844], [1440, 900]]) {
    const p = await browser.newPage({ viewport: { width: w, height: h } }); p.on('pageerror', (e) => check(false, 'replied: ' + e.message))
    await p.route('**/api/review?*', async (r) => { const x = await r.fetch(); const j = await x.json()
      if (j.items?.length) Object.assign(j.items[0], { replied_ms: j.items[0].date_ms + 60000, disposition: 'handled', choice: null, priority: 'P3' }); r.fulfill({ response: x, json: j }) })
    await p.goto(BASE + '/#/review'); await p.waitForSelector('button.rv-chev')
    const tag = p.locator('.tag', { hasText: 'Already Replied' }); const c = p.locator('.card', { has: tag })
    check(await tag.count() === 1 && await c.locator('select[aria-label="Action"]').inputValue() === 'handled', `Already Replied ${w}: label + Move to Handled`)
    await c.locator('button.rv-chev').click(); check(await c.locator('text=Already replied:').count() === 1, `Already Replied ${w}: open card says when`)
    await p.screenshot({ path: SHOTS + `replied-${w}.png` }); await p.close()
  }
}
{ // Amounts highlighted on a Review card (R161)
  const p = await browser.newPage({ viewport: { width: 1440, height: 900 } }); p.on('pageerror', (e) => check(false, 'amounts: ' + e.message))
  await p.route('**/api/review?*', async (r) => { const x = await r.fetch(); const j = await x.json()
    if (j.items?.length) Object.assign(j.items[0], { summary: 'Your invoice has been paid. $119.27 has been charged; delivery between 18 and 22 December 2026.' }); r.fulfill({ response: x, json: j }) })
  await p.goto(BASE + '/#/review'); await p.waitForSelector('button.rv-chev'); await p.locator('button.rv-chev').first().click()
  await p.locator('.txt .amt', { hasText: '$119.27' }).first().waitFor({ timeout: 8000 })
    .then(() => check(true, 'Review card highlights the amount'), () => check(false, 'Review card highlights the amount'))
  check(await p.locator('.txt .dchip', { hasText: '18 and 22 December 2026' }).count() >= 1, 'Review card marks the date (R236)')
  await p.close()
}
await browser.close()
console.log(fails.length ? `\n${fails.length} FAILED` : '\nALL PASSED')
process.exit(fails.length ? 1 : 0)
