# Open work — per feature: state + next step

- **Review Send row choice (R215) + Inbox wins (R216, D111), 0.1.86:** tests + smoke. Next: the user sends one reply from Review with *Move to 0. Handled after sending* unticked (card stays), and checks the Equashield conversation moved back in Gmail is on Review.
- **Prospect → Customer (R233), 0.1.100:** build + smoke. Next: the user opens Wave Neuroscience (Prospects is marked), clicks ✓ Now a customer, checks Customers is marked and Since shows the year.
- **Only Inbox mail (R223, D109), 0.1.90:** `test_update.py` (typed lists, deleted for good, read / unread skipped). Next: the user archives one email in Gmail and opens Review: the card is gone. The first update after 0.1.90 counted 405 changed conversations (read / unread then counted; fixed the same day).
- **Reply Cc box (R224), 0.1.91:** smoke (phone + desktop: Reply all shows Rami in Cc, removed = not sent). Next: the user removes a Cc on a real Reply all. Idea: the same full Cc line on the Review *Draft reply* row.
- **Inbox check (R226), 0.1.92:** unit test only. Next: after an update, an email moved to 0. Handled in Gmail before 0.1.90 is gone from Review (`inbox_fixed` > 0 once, then 0).
- **Update resumes where it stopped (R229), 0.1.94:** unit test only. Next: restart the backend during a big update; the next run's counter should start near where it stopped (`resumed` in the result).
- **Inbox first on Gmail updates (R227, D105), 0.1.92:** unit tests only. Next: the user keeps Review on Today / Last 7 days, clicks Scan now during a big update and checks that *Your Inbox is up to date* comes within a minute. Idea: show *N of M Inbox* separately in the bar.
## Open work

- **Search by question (R238, D112), 0.1.104:** `test_smartsearch.py` (11) + smoke step; checked in the browser on demo
  data. Not tried on the real mailbox or with a real Claude call yet. Next: the user restarts the backend, asks
  *emails from <customer> about <subject>* with Local, then AI, and checks the chips and the cost line. Ideas: click a
  chip to drop it; Hebrew question words for Local (AI handles Hebrew already).
- **Side menu (R239):** email under the logo, foldable sections, pinned bottom box, sticky top bar. Next: the user checks on desktop and phone that folding feels right and the bottom box stays put on a short window. Not tried live.

- **Home Momentum (R228, D106), 0.1.93:** `test_home.py` + smoke steps; live DB read-only shows 35 → 209 open since June.
  Next: the user restarts the backend, opens Home and checks the Backlog number feels right. Idea: a real close date for
  mail archived in Gmail (history `labelsRemoved` INBOX time) instead of "closed the day it came".

- **Faithful AI drafts (R218, D104), 0.1.86, Help 0.1.89:** tests + 3 Sonnet calls on a DB copy (FSV6: *Hi Netta, Please
  update the budget Excel…*). Open: it still restates facts they wrote (dates, amount); Review *Draft reply* rows drop the
  `note`. Next: the user writes an English instruction on a Hebrew conversation and checks the reply. The bad draft was
  sent to Netta on 2026-12-09 08:08 (with the AI's note on top).
- **Note on an email (R219, D103), 0.1.86:** tests + smoke (phone + desktop: add, show, remove). Smoke 2026-12-10 (own server, port 8079):
  527 passed; known fails only (phone *releases*, side panel Tasks step `smoke.mjs:1084`). `test_api` fails now and then with
  *cannot commit - no transaction is active* on a VIP save (shared connection, R109). Next: the user restarts the backend, clicks 📝
  on a Review card. Idea: show the note on Home / Tasks / Search lists too.
- **HTML replies (R231, D108), 0.1.96:** send + drafts multipart, formatting bar, formatted paste. Next: the user pastes
  from Word / Gmail and sends one to themself to check the look. Open: Forward note has no bar; marks show while typing.
- **Data sources (R214, D102), 0.1.85:** tests + smoke (reply box search + Add, Data sources screen). Next: the user clicks
  ＋ Source on a link in a customer's Links in mail, then 🔗 Data source in a reply. Ideas: offer data sources to *Write with AI*
  (a `<sources>` block), and Review *Draft reply* rows have no 🔗 tag yet.
- **Links found in mail (R213, D101), 0.1.84:** tests + smoke (person page, phone + desktop); ~0.3 s for all time on the live DB.
  Next: the user opens a customer page → Links in mail, switches to All time, and opens a conversation summary with links.
  Smoke run (port 8073) stopped at the Home *Smoke critical phone* Done step (`smoke.mjs:322`), not this change.
- **Deal tab (R207, D100), 0.1.78:** tests + live run for the 11 prospects ($0.12). Not in the smoke test yet. Next: the user
  opens Bedfont → Deal and checks the terms history. Idea: own types that *work like* Prospect (none today) and Leads.
- **Phones + addresses (R202, D97), 0.1.73:** smoke check passes (phone + desktop). Next: the user opens *Car Replacement*,
  checks the dealer address / phone icons and the map icon. Idea: Israeli / Hebrew addresses (not found in free text today).
- **Attachments on Review cards (R196), 0.1.67:** tests + smoke check. Next: the user opens the *Login Fix* card from
  Nikunj and clicks `LOGIN_FIX_FOR_….md` (opens as plain text).
- **Topic page (R201, D96), 0.1.72; analysis → key facts + fields (R204, D99), 0.1.75; smoke 0.1.77:** tests + smoke.
  Smoke stops after it at the known side panel Tasks step; *phone: releases* fails (desktop passes), not looked into. Next: the user opens *Car Replacement*, ＋ Add under Ask the AI
  (when the lease ends, who to call, can I change the car, cost), clicks Learn again (one Opus call), checks the answers.
  The *Contract, lease or renewal* wizard prompt appears after the backend restarts (seeded at start).
- **Writing guide learning (R198, D94), 0.1.69:** tests + smoke; the user's guide loaded live (version 1). Next: the user writes
  a draft with Improve, comments on it, sends; after a few, Suggest changes on Playbook → Writing guide. Review *Draft reply*
  rows (0.1.71) send the mode and the approved / sent text, but have no comment + Rewrite box.

- **Key facts & links (R195, D93), 0.1.66:** tests + smoke (phone + desktop). Next: the user opens Marani Health (or the
  customer from the screenshot), 📌 the login / dashboard lines of its Customer summary, and checks the box.

- **Company page People table (R186), 0.1.61:** demo + smoke only. Next: the user opens GE HealthCare → People. Idea:
  phone + LinkedIn columns (add `phone`, `linkedin_url` to the `org_detail` people query; backend save restarts a running scan).

- **Deel Expenses topic, data fix 2026-12-06 (no code, no release):** 14 T-Mobile / Verizon bill / payment conversations
  (Sep 6 – Dec 6) added straight to `topic_threads` (topic id 5, `deel-expenses`); 6 were already there, 29 in total.
  Match: sender t-mobile / verizon / vzw + invoice|bill|billing|subscription|payment|receipt|statement|charge in subject,
  snippet or text. **Open:** 11 Uber emails (8 Uber Eats orders, 2 *[Personal]* trips, 1 reservation) were left out; they
  were saved as junk with no text. Waiting for the user: add all, only Eats, or none. Idea: a topic rule by sender
  so new bills join on their own.
- **To me / Cc (R173, D88), 0.1.52:** tests + smoke check only. Next: the user opens Review and checks the tags on a few
  real cards (aliases count when sent from; add others to `MY_EMAILS`).
- **Sales finder (R165, D84), released in 0.1.50, hints 0.1.53:** tests + dry run on a DB copy (24 added, 55 suggested).
  `RULES = "2"` re-read everything after an early build ran live. Next: the user opens the Sales topic and Review, clicks ✕
  on the wrong ones (2 pool-service quotes are expected).
- **Stub text parts (R161, D82), 0.1.49:** live DB repaired (033: 1,808 emails took Gmail's preview; Supabase $119.27 found). 034 queued 270 conversations (last 60 days) to be read again at the next update. Next: after the next update, the Supabase card shows *Visa …* (or whatever card the email names); check `reread_threads` is empty.
- **Star types (R147, D80), 0.1.44; star / unstar (R144, D79), 0.1.43:** verified live 2026-12-08 (R234): Red bang on the Fireflies recap went to Gmail as `RED_CIRCLE` + `STARRED`; no fallback. Open: the user checks the Gmail screen shows it (reload; type *In use*).
- **Done tasks → Handled (R153 Review *Select for Handled*, R154 task box), 0.1.46:** tests + smoke only. Next: the user marks a task Done, opens Review, clicks Select for Handled, approves, and checks Gmail.
- **Undo an action (R142, D78), 0.1.43:** tests + build only. Next: the user moves one email to Handled, clicks Undo on the Done message, and checks Gmail.
- **Review leaves out moved mail (R148), 0.1.45:** tests only. Next: the user trashes a conversation in Gmail, opens Review, the card is gone.
- **Approve and run in the background (R137, D76), 0.1.42:** `frontend/src/actionJobs.js` (queue, problem state, drafts kept) + `ActionJobs.jsx` (toasts, problem window). Not tried live.
- **Review remembers the picked action (R136, D77), 0.1.42:** tests + smoke only. Next: the user picks Trash on a card and refreshes the page.
- **Task details + notes (R134, R135), 0.1.42:** `TaskDetails.jsx` (Tasks), `TaskNote.jsx` (Tasks + conversation side panel); fields on `tasks`, no migration.
- **Formatted email (R128, D72):** not tried live. Next: the user opens Rami's email (Nov 30) and clicks Formatted. Attachments are now listed under each email (R152) and open online or download (R160, 0.1.49); not tried live. Next: the user opens a Word / Excel attachment by its name.

- **Review keeps your place (R225), 0.1.97:** build + smoke step only. Next: the user sends a reply with Move to Handled from a card lower on Review and checks the page does not jump.
- **0.1.40, not tried live:** Send and its *Move to Handled* (R116, R120): next, the user sends one reply with it ticked and checks Gmail.
0. **People profiles (D62):** not tried live (0 written). Next: the user writes one for a VIP, checks quality and cost, then
   the batch. If too thin: Lusha / Apollo, the user decides.
1. Scan finished back to **Mar 1, 2026** (15,803 conversations, 2026-11-29). **User:** press Refresh on the People
   dashboard, then review Insights together. **Saving a file in `backend/app` restarts the dev backend and kills a running
   scan**: check no scan is running first. An earlier scan queued in memory is lost on restart.
2. **R40 — Waiting on them for colleagues:** today `analysis.py` skips internal threads, so a request to a colleague
   that gets no answer is not tracked. Proposed: include internal, with an Internal / External filter (recommended), or a
   separate "My team owes me" tab. Waiting for the user's choice.
2e. **Cards (R70, D52), released in 0.1.16:** About + How to work with them per person / company, used by Write the draft. Next: the
   user fills a card for a VIP (e.g. Shir Frank) and writes a draft to them.
2f. **Conversation summary (R73, D54), released in 0.1.16:** not yet tried live; next: the user opens the GE *PC verification* card.
2j. **Claude usage can under-count (D60):** (1) `messages.parse` raises on a cut-off answer before `ai_usage.record`: assistant,
   brief, knowledge, orgsort, reply_style, summaries, topics. The assistant's daily cap misses that spend too. (2) Declined
   fallback attempts (`usage.iterations`) are not added. Fix: record from the raw response, and sum billed iterations.
2g. **Charges:** money paid *to* the user ("Payment received", e.g. a customer paying Orcanos) is found as a charge, so it
   shows as 💳 and a receipt, so Review suggests Handled. Idea: mark it as incoming.
2h. **Intermittent test failure (found 2026-11-29):** `test_people_stats` / `test_api` sometimes fail in
   `profiles._from_mail` (`sqlite3.InterfaceError: bad parameter or other API misuse`, or a row with no columns). Likely two
   (seen again 2026-11-29 in smoke runs: 500 on `/api/orgs`, `/api/orgs-sort`, `/api/home/stats`; once in pytest `crm.rev`.)
   threads using the one shared SQLite connection; it can happen in the app too. Not fixed.
   Also seen on `/api/orgs`, `/api/orgs-sort`, `/api/usage`, `/api/usage/tile` (500s, random smoke failures; R106). Requests
   share one `S.con` (`check_same_thread=False`). Likely fix: one connection per request thread, or a lock in `db.Conn`.
2d. **My assistant is live** (5 instructions; 79 actions, all plain rules; 6 Claude calls, $0.07): next, the user reviews
   its 43 Review suggestions. **0.1.15 not yet tried live:** Add To / Cc on a real
   draft, suggested company types on the real Customers list (Ask Claude costs money — the user clicks).
2c. **Reminders (R59/R60, D46): released in 0.1.12; cards reworked in 0.1.15.** The user opened it (first cards were unclear and wrong). Live cleanup ran 2026-11-29 (263 dropped, 36 upcoming). Open: the user clicks Find again (restores 27 past dates); tune noise (promos, Google notices) with Not a reminder / Don't find. A `FINDER_VERSION` bump changes live reminders at the next load, so measure on a `backup()` copy first (a plain file copy misses the WAL). Idea: Claude for unclear dates.
2a. Idea: suggest a kind of work from similar past threads (search by meaning), not only domain + words.
2b. Tune junk / repeat / overlooked rules on the real scan (expect false positives; fix them through the Playbook defaults).
3. Milestone 2b, done in 0.1.2 and not yet tried live: incremental update (history API, D25) and Google sign-in (D24).
   Still open:
   - Update from the app: done in 0.1.3 (Scan now + auto-update).
   - Write consent: done — drafts (`gmail.compose`, D31) and Gmail changes (`gmail.modify`, D37), each its own token. Not yet allowed live.
4. Milestone 5: Claude summaries and recommendations per thread, AI reply drafts using the Playbook tone, Teach flow
   (rule proposals from overrides, rule versions).
5. Milestone 6: search by meaning done and live (D33; full index 8,542 emails, 2026-11-29). Smoke test stops at the desktop People step (not search) — fix. Still open: knowledge items (issues / decisions) with evidence; use meaning search to gather mail for Learned topics.
6. `validation/` package.
6a. 331 charges older than 60 days (Scan earlier mail, before 0.1.23) are still stored: ask before deleting.
7. Fly.io — **on hold: "for now just local" (user, 2026-11-28).** Don't deploy or prepare cloud resources until asked.
- **Smoke test, 2026-12-06 (0.1.47):** `run_tests.bat` from two sessions at once collides on port 8049 (each run kills the
  other's test server), so smoke steps fail at random; run it from one session at a time, or on a free port
  (`APP_URL=http://127.0.0.1:8059`, fresh server per run). *+ Add note* step fixed in 0.1.55 (a task from Review starts
  with a note → *Edit note*). **Still open (0.1.55):** the conversation side panel Tasks step (`smoke.mjs` ~846, *Smoke
  panel task*) times out: with one open task per conversation (`tasklink.py`), *Add* on `t-today-halden` updates the
  existing open task instead of adding a row. The step must follow the new rule (owner: the one-task session).
  Send checks now allow the quoted earlier emails under the text (R151).
- **Customer tag + summary (R168, D86), 0.1.50:** tests + smoke only. Next: the user opens Oxford Brain Diagnostics from
  the tag on its Review card; the first summary is one Sonnet call; check quality and any wrong tags (`MIN_NAME`, name cleaning).
- **Person page + signature details (R188, D91), 0.1.62:** tests + smoke (phone + desktop) + read-only dry run on the live DB (138 of 296 people you wrote to get details), smoke passed again in the 0.1.63 run. Signatures fill in after the next scan. Next: the user opens a few outside people, checks Contact and What to know (one Sonnet call each on first open).
- **Review topic chips (R179), 0.1.55 / 0.1.56:** build + smoke check only. Next: the user hides a topic on Review and reloads.
- **Smoke test, 2026-12-06 (0.1.56, own server on port 8061):** backend tests all pass; smoke: Review topic chips pass (phone); two runs stopped at
  different later steps (Thread *Gmail does not answer = the text stays*, `smoke.mjs:171`, waiting for the *Text* button; and
  *Hidden from this topic*), other sessions editing at the same time. Not Review; not looked into.
- **Smoke test, 2026-12-06 (0.1.50, own server on port 8059):** 96 checks passed (incl. the 3-month line on phone + desktop);
  the phone run then stopped at *Home shows the critical task* (`smoke.mjs:256`, Done at 267), while other sessions were editing
  Home / `HomeCharts.jsx` / `db.py`. Not checked again since.
- **Smoke test, 2026-12-07 (0.1.74, own server on port 8067):** 471 checks passed, incl. the Review Send row (R192 / D98). Known fail: phone *releases shows "Release notes"*. The run stopped at a topic page step waiting for *People involved* (topic page reworked into tabs in 0.1.72, R201): the step must follow the new tabs (owner: the topic page session).
- **Shared SQLite connection (R109) — fixed in 0.1.103:** Next: the user opens the app with a scan running; Review loads first time. live mode now uses `db.ThreadCon` (one connection per thread); demo still shares one `:memory:` connection. Was: all API threads use one connection (`S.con`). `cached_statements=0` stopped most parallel-request errors; `/api/review` still fails now and then under stress, and a `Tx` on one thread can take in another thread's writes. Proposed: one connection per request thread.
