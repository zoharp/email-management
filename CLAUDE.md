# Orcanos Mail — Development Guide

"The digital me": private daily email review on Gmail, with a built-in CRM (customers, people, interaction history),
tasks, insights (overlooked requests, waiting on them, long threads, people and personal behaviour), a Playbook the
user teaches, learned topics (cited AI briefs), and search. Single user now (zoharp@orcanos.com), multi-user ready.

GitHub: https://github.com/zoharp/email-management — **never push without explicit approval.**

### Current version
- **App:** `0.1.37` (2026-11-29). Suggested company types: ✕ survives Ask Claude (D67, R109).
  0.1.36: Overlooked *Move to Handled* corrected (D66, R108). Not yet clicked live.
  0.1.35: Topics found by name, never by slug; Create refuses a used name (D65, R107).
  0.1.34: Rename a type: fixes to the 0.1.16 feature (R106).
  0.1.33: Topic people actions fixed and explained in Help (R104).
  0.1.31: Cleared due date = no date; side panel Tasks tests (R75, R102).
  0.1.30: Coming up: Find again restores dates a re-read dropped (R86, D46).
  0.1.29: New topic with an existing name adds to it (R77 fix).
  0.1.28: Reply Add To / Add Cc fixes (D64, R100); never an old search result.
  0.1.27: Help + smoke check for *N days ago* on Review cards (R98; shipped in 0.1.16).
  0.1.26: Receipt → Handled corrected: failed payment / bill due anywhere in the email, My
  assistant and delivery / trip keep their suggestion (D63, R97).
  0.1.25: LinkedIn profile fixes (D62).
  0.1.24: My assistant fixes: unread Plain rules do nothing, Undo keeps your change, Review
  suggestions end on newer mail (D61, R94).
  0.1.23: Charges always within 60 days (R93).
  0.1.22: Claude usage: local days, Help says what is not counted (D60, R91).
  0.1.21: New company type: *Works like* must be chosen, no Partner default (D59, R90).
  Not in it: Home, logo cache, star / Coming up fixes (Unreleased, other sessions).
  0.1.20: Help: less left margin; Safety page corrected (`gmail.modify` can send, the app has no
  send code); `test_help.py` (R87).
  0.1.19: Insights: VIPs after P1–P3 on every list, not only Overlooked; Removed lists sorted (R85).
  0.1.18: Back + breadcrumb (D57, R80); Coming up: amount + card (D58, R82), topic labels, star
  icons (R81); several topics per conversation (R77); company name / logo / website (D56, R74). Not in it: Home
  (`home.py`, 023), in progress in another session.
  0.1.17: Tasks in the conversation side panel (R75); *Task ✓* on Insights cards (R76); Help and
  browser checks for @ (`Mention.jsx`, R78).
  0.1.16: **Scan earlier mail** + *Not scanned* months (D55, R71); conversation summary
  (D54, R73); cards for people and companies (D52, R70); Overlooked *Move to Handled*; topic people hide / move (019).
  0.1.15: **My assistant** (`#/assistant`, standing instructions in plain words, Claude under a
  daily cap, Undo, Gmail steps only suggested, D51, R67); reply **Add To / Add Cc** (R68); own company types (018);
  suggested company types + Ask Claude in the background (012); receipt / refund → *Move to Handled*; star types;
  LinkedIn + Write profile (016); clearer Coming up cards + date-finder fix; topics with no words connect nothing.
  0.1.14: Review cards show charges (💳 $4.99 · …4400, D50); Playbook → VIP rules (D48); Claude usage tile +
  screen (D49); Insights order by priority / date; @ to add a person; Help in pages; rename a topic.
  0.1.13: release notes link (side menu *v… · Release notes*, *New* until opened → `#/releases`) + version
  management (`tests/test_version.py`, D47).
  0.1.12: Reminders: **Tasks → Coming up** — dates found in mail after every scan (delivery,
  meeting, due, payment, renewal, travel) + reminders added by hand, Remind me → task, date chip on Review cards; a
  delivery / trip is never *Draft reply* (D46, R59, R60).
  0.1.11: Top-bar status lights: Gmail (green / amber demo / red) and Claude (key set or not), click → Settings (D45).
  0.1.10: Search by meaning covers the whole mailbox (8,542 emails, D33); a broken model
  download heals itself.
  0.1.9: Review checks today's sender rules before the junk mark saved at scan time; a *trash*
  rule counts as junk; VIP changes re-apply the rules too (D42, R55).
  0.1.8: Review cards keep their task (*Task ✓*, *Open task ✓* → `#/tasks/<id>`, D43);
  a task or handling turns a Trash suggestion into Keep (D44); sender rules re-apply to saved mail (D42); Review **Select all** (R53).
  0.1.7: Knowledge pages (teach from notes + files / folders / web, cited, D41) open
  from the Teach dialog (*Add sources →*) and the Taught list. Review ranges Last 30 / 90 days (R49).
  0.1.6: Teach the AI explains what to put and that keep / junk rules belong in
  Playbook → Sender rules (D39); ALLOW switch remembered (D40).
  0.1.5: Review remembers the last range + filter (D38), Allow Gmail changes (`gmail.modify`, own
  token, D37), junk cards explain the missing summary.
  0.1.4: AI reply drafts (Allow drafts, D31), Teach on every message + How I write, How I
  reply (D32), knowledge pages from sources, People editing + dashboard (D35), Review handling / kinds of work (D34),
  Review card summaries (D36), search by meaning (D33).
  0.1.3: Scanning in the app (Scan now, auto-update every 15 min, Connect Gmail), Insights
  card actions + Handled rule, Topics (categories, Facts, AI wizard), Teach AI.
  0.1.2: Sign in with Google (identity only) and incremental update from Gmail history.
  Release notes: `release_notes.json`; changes: `CHANGELOG.md`.

### Managing the version (D47, from 0.1.13)
- One version for the whole app, in four places: `backend/app/main.py` `VERSION`, `frontend/package.json`, the **first**
  `release_notes.json` entry, and the *Current version* line above. `tests/test_version.py` fails if they differ, or if
  release notes are not newest-first / unique.
- Every user-visible change ships as a new version: patch (0.1.X) for features and fixes while the app is pre-1.0; minor
  (0.X.0) for a milestone or a breaking data change; 1.0.0 = first sellable release.
- Work not yet released goes under `## Unreleased` in `CHANGELOG.md`; it gets a version (release note + bump) when done
  and tested. Two sessions must not both claim the same number — check `release_notes.json` before bumping.

## ▶ Handover — where we stopped (2026-11-29)

**Read this first in a new chat.** The user works **step by step**: give ONE step, wait for "next"/a screenshot, then
the next. Short answers. Don't run things on their mailbox; they run `scan.bat` themselves.

Done with the user, in order:
1. Google Cloud project **`email-management`**, Gmail API enabled, consent screen **Internal** (orcanos.com Workspace),
   scope `gmail.readonly` only, Desktop client "email-management scan" ("AI-powered agent" box **unticked**).
2. `backend/secrets/client_secret.json` in place (git-ignored); sign-in done → `backend/secrets/token_readonly.json`.
3. Scan started: mailbox has ~358,800 messages. Two runs stalled on Gmail **403 rateLimitExceeded** (too fast).
   The user stopped all scans. **309 conversations are saved** in `backend/data/mail.db` (110 kept, 199 junk),
   4 errors in `backend/data/reports/scan-errors.log`.
4. Fixed in 0.1.1: adaptive pacing, resume, per-thread error log, window pause, Sep→today default.
5. 0.1.2: once a full scan finishes, `scan.bat` **updates** from Gmail history (`sync.run_update`, D25). Before
   that, and when the cursor has expired, it falls back to the date window.
6. 0.1.2: **Sign in with Google** (`auth.py`, identity only `openid email`, owner only, 30-day `om_session` cookie).
   - `run_dev.bat` opens the scanned mailbox by default; `run_dev.bat demo` opens the demo.
   - The access key is optional (needed only on the phone).
   - Settings has **Sign out**.
   - Google sign-in is **not yet tried live**.

**Done 2026-11-29:** scan finished (1,957 conversations); Google sign-in works live.
**In-app scanning (2026-11-29, user: "an app I will sell someday — no scripts to click"):** the top bar shows
*Updated N min ago* + **Scan now** (progress while running); the app also updates itself every `AUTO_SCAN_MINUTES`
(default 15) — automatic updates wait for **Show** so ticked rows aren't lost. No Gmail token → **Connect Gmail**
(`/api/auth/google?gmail=1`: `gmail.readonly` offline, stored as `token_readonly.json`). Code: `refresh.py` (update /
catch-up / first scan, shared with `scan.py`), `syncjob.py` (background thread, own SQLite connection, WAL +
busy_timeout), `/api/sync` GET/POST. `scan.bat` is now optional (power users). **Not yet tried live** — next: the
user clicks Scan now; then review Insights (Overlooked, Noise) and tune `classify.py` / `analysis.py`.
**To make it sellable (open):** onboarding for a brand-new user (no mailbox yet → sign in → Connect Gmail → first
scan, no scan.bat), multi-user sessions, Google OAuth verification for the restricted `gmail.readonly` scope.

Not committed since `392e5c9`, so commit only when asked.

The original spec files (`design/README.md`, `BUILD_SPEC.md`, `DATA_AND_LEARNING.md`, `IMPLEMENTATION_PLAN.md`)
are **missing from disk** (deleted outside these sessions). They are still in git at `392e5c9`: restore them with
`git checkout 392e5c9 -- design/` if needed, and ask the user first.

## Where things are

| Looking for | Open |
|---|---|
| Every user request and its status — **check before calling anything done** | [design/REQUIREMENTS_LOG.md](design/REQUIREMENTS_LOG.md) |
| Decisions (override the design package) | [design/DECISIONS.md](design/DECISIONS.md) |
| Behaviour, screens, Gmail actions (original spec) | [design/BUILD_SPEC.md](design/BUILD_SPEC.md) |
| Data model, teaching, knowledge (original spec) | [design/DATA_AND_LEARNING.md](design/DATA_AND_LEARNING.md) |
| Build order, acceptance tests (original spec) | [design/IMPLEMENTATION_PLAN.md](design/IMPLEMENTATION_PLAN.md) |
| Google OAuth client setup | [design/GOOGLE_SETUP.md](design/GOOGLE_SETUP.md) |
| Scripts, Fly.io | [DEPLOYMENT.md](DEPLOYMENT.md) |
| In-app help (served at Help, `Help.jsx`: first `#` = Start here, `#` = menu group, `##` = page at `#/help/<slug>`) | [user-manual/HELP.md](user-manual/HELP.md) |
| Mockup | https://claude.ai/artifact/WxiCGEM752yw6W7Em2tg29 |
| Gmail API calls used | global skill `~/.claude/skills/gmail-api/` |
| Real November review (private, not in git) | `design/NOVEMBER_2026_REVIEW.md` |

## Code map

| Area | File |
|---|---|
| Schema | `backend/app/migrations/` 001 init · 002 insight marks + topic threads · 003 teachings · 004 topic wizard · 005 people stats · 006 writing lessons + draft requests · 007 knowledge sources · 008 reply profile · 009 thread summaries · 010 handling · 011 reminders · 012 org suggestions · 013 VIP rules · 015 charges · 016 person profiles · 017 assistant · 018 org types · 019 topic people hidden · 020 cards · 021 thread briefs — **never edit an applied migration** (D29) · runner `backend/app/db.py` |
| Gmail adapters | `gmail/base.py` (interface) · `gmail/fake.py` · `gmail/live.py` (read-only) · `gmail/parse.py` |
| **The only Gmail write path** | `gmail/guard.py` ← `actions.py` (preview → confirm token → execute → re-sync) |
| Sync + junk/repeat filter | `sync.py` · `classify.py` · user rules `playbook.py` · **rules → saved mail** `sync.apply_rules` (D42: SyncJob trigger `rules` after any rule / VIP change and every update; `/api/playbook/apply-rules`; only junk → kept is read again from Gmail) |
| Review recommendations | `review.py` · range + filter remembered per browser (`localStorage` `om-review-*`, D38) in `Review.jsx` |
| Reminders (Tasks → Coming up) | `reminders.py` (plain date finder over kept mail, cursor `reminders_cursor`, after every scan + on Review / Coming up load; manual reminders; Remind me → task; skip by domain + kind; 011, D46) · `/api/reminders*` · `ComingUp.jsx` (tab in `Tasks.jsx`, `#/tasks/coming`; `RemindLink` + date chip on Review cards) |
| My assistant | `assistant.py` (017: instructions → plain plan `understand` / Claude `_ai_pass` under the daily cap `assistant_cap_usd`; `act` = task / handle / vip / company_type / review suggestion; `assistant_actions` log + `undo`; dedup; runs from `_after_refresh`, on add / change, Run now; Review card via `review_suggestions` + `apply_to_review`, D51) · `/api/assistant*` · `Assistant.jsx` (`#/assistant`) |
| Automatic VIP | `vip.py` (rules `vip_rules` 013: company / domain / role / company type / writes often; `people.vip_set='user'` = hand mark wins, `vip_reason`; `apply` at boot, on rule or company-type change and at the start of `sync.apply_rules`; suggestions; *Say it in your words* plain parser, D48) · `/api/vip*` · Playbook tab **VIP rules** `VipRules.jsx` · person page reason |
| Charges (Review chip 💳 $4.99 · …4400) | `charges.py` (plain finder: amount, currency, card last 4 / brand, refund; person-written mail needs a card; cursor `charges_cursor`, always the last 60 days; 015, D50; raise `RULES` when the finder learns new words → last 60 days read again once, D58) · after every scan + on Review / Coming up load · `ChargeTag.jsx` (Review, Coming up via `for_reminders`) |
| Insights | *Task ✓* / *Open task ✓* on cards (R76): `task` added in `/api/insights` outside the cache, `makeTask` in `Card` · Order by: `order()` in `Insights.jsx` (P1–P3, `vip`, list weight; or `last_ms`) · `analysis.py` (Handled rule D27; card marks in `insight_marks`; Gmail star types `STAR_TYPES` / `star_types()` → `StarTag` in `Insights.jsx`). *Waiting on them* = last message mine + `REQUEST` words + ≥ 3 days, **internal skipped** (R40 open) |
| Review card summaries | `summaries.py` (plain always; Claude once per newest email in `thread_summaries` 009 + 021, D36, D54) · `/api/review/summaries` |
| Conversation brief (Review card + Thread) | `brief.py` (021: `message_quotes`, `thread_briefs`, `thread_brief_parts`; splits quoted / forwarded history, Claude gets only uncovered emails, D54) · `/api/threads/{gid}/brief` GET (saved) / POST (add new) · `Brief.jsx` |
| Review handling | `handling.py` (priority, owners → task, kinds of work `work_types` / `thread_handling` 010, D34) · `/api/handling`, `/api/work-types` · Review `HandlePanel` / `Suggestion` · Playbook `WorkTypes.jsx` · `Prio` badge in `App.jsx` |
| People profiles | `profiles.py` (LinkedIn link: typed `linkedin_src='user'` wins, else from their mail when the slug has part of their name, after every scan / on open, or `web` from a profile run; Claude + web search profile → `person_profiles` 016, on click only; no email text to Claude; `avg_cost` = measured; batch for VIPs / leads in `BatchProfiles` on People, D62; never fetches linkedin.com) · `/api/people/{id}/profile`, `/api/profiles/candidates` |
| People / companies | `crm.py` (category, phone, emails, merge, `crm_rev`; own company types `org_types` 018, `/api/org-types`) · suggested types `orgsort.py` (012, rules + `settings.orgsort_instructions` + Claude `AiJob` in the background, `/api/orgs-sort*`) · dashboard `people_stats.py` (005, two-level cache D35) · `People.jsx`, `charts.jsx` |
| Cards (person / company) | `cards.py` (020, D52: `notes` = About, `instructions` = How to work with them; `<cards>` block for everyone the reply goes to + their companies; `for_thread` → `/api/threads/{gid}` `cards`) · `screens/Card.jsx` `CardFields` on the person page, company page, Thread side panel |
| AI drafts | `drafts.py` (instruction + tone + cards + How I write trusted, emails data, no tools; template without a key; `draft_requests` 006) · `/api/drafts/write` |
| Knowledge pages | `knowledge.py` (sources: files / folders / URLs; cited page; 007) · `/api/knowledge/*` · `Knowledge.jsx` |
| Search by meaning | `semantic.py` (local embeddings + sqlite-vec `message_vec`, background `Indexer`, D33) · `/api/search` · `/api/settings/semantic` |
| Topics (Claude) | `topics.py` (`find_key` by name, `free_key`: never look a topic up by `_slug`, D65) — categories, Facts (no AI), `claude-opus-5-5` briefs, structured output, `fallbacks: default`, emails as data, no tools |
| AI wizard | `wizard.py` — editable prompts (`ai_prompts`), runs in `topic_analyses`; web search only when ticked (D28) |
| Teach AI | `teach.py` — `teachings`, added to prompts in `<taught>` (D30) |
| How I reply | `reply_style.py` — facts from sent mail + Claude style → `reply_profile` (008) and `writing-learned-*` lessons used by drafts per audience (D32) · Playbook tab `ReplyStyle.jsx` |
| Read-only scan CLI | `scan.py` (`scan.bat`: `--update --since 2026-09-01` = Gmail history since the last scan's cursor via `sync.run_update`; no/expired cursor → date-window scan; errors → `backend/data/reports/scan-errors.log`) |
| In-app scan | `refresh.py` (`scan_earlier`, `settings.scan_from`, D55) · `syncjob.py` (SyncJob + AutoRefresh; queue for earlier scans) · `/api/sync` · `SyncBar` in `App.jsx` |
| Claude usage and cost | `ai_usage.py` (one row per Claude call, cost frozen, `record()` never raises; credit typed by the user; 014, D49) — call `ai_usage.record(con, user_id, source, resp, detail)` after **every new Claude call** and add its label to `SOURCES` · `/api/usage`, `/api/usage/tile`, `/api/usage/credit` · `Usage.jsx` (`#/usage`, `UsageTile` in the side menu) |
| Status lights | `StatusLights` / `lights()` in `App.jsx` (top bar + side menu) ← `/api/status` `gmail_connected`, `gmail_can_draft`, `claude_ready` |
| Back + breadcrumb | `frontend/src/nav.jsx` (D57): `go`, `leaveTo` (screen deleted / renamed), `useNav` (state Back restores), `useTitle` (breadcrumb name) — **new screens use these; no own back links** |
| API | `main.py` (FastAPI; serves `frontend/dist`) · Google sign-in `auth.py` (loopback redirect to `FRONTEND_URL/`, signed `om_session` cookie, key in `backend/secrets/session_key`) |
| Demo data | `fixtures.py` (synthetic, `.test` domains, anchored to 2026-11-28) |
| Frontend | `frontend/src/App.jsx` (shell, routes, `Hint`, version link → `ReleaseNotesScreen` `#/releases`) · `Mention.jsx` (`@` people picker, `RecipientInput` for Add To / Cc) · `screens/*.jsx` · `lib.js` (api, safe Markdown) · `styles.css` |
| Tests | `backend/tests/` (pytest, 192 — incl. `test_version.py`, `test_thread_topics.py`, `test_assistant.py`, `test_orgsort.py`, `test_org_types.py`, `test_star_types.py`, `test_apply_rules.py`, `test_drafts.py`, `test_handling.py`, `test_knowledge.py`, `test_people_stats.py`, `test_reply_style.py`, `test_semantic.py`, `test_summaries.py`, `test_auth.py`, `test_update.py`, `test_sync_job.py`, `test_teach.py`, `test_wizard.py`) · `frontend/e2e/smoke.mjs` (Playwright, phone + desktop) · `run_tests.bat` |

## Stack (D1–D3, D7)

FastAPI + SQLite (FTS5; `sqlite-vec` later) · React + Vite · Google OAuth · Claude API. Local now, Fly.io + Litestream later.
Dev ports: backend **8040**, frontend **3040**, test server **8049** (8000 = Orcanos QMS, 8010/3010 = traceability-matrix,
8030 = Release Console, 3000 = quiz-management).

## Rules

- **Gmail consent (user, 2026-11-28): nothing acts on the real Gmail without the user's specific instruction or consent.**
  - Claude in a dev session: no `mcp__claude_ai_Gmail__*` call (read or write) without asking first, every time.
  - The app: `GMAIL_MODE=fake` by default. The scan uses `gmail.readonly` only. Live label/Trash writes need write
    scope **and** the *Allow live Gmail changes* switch (typed ALLOW, remembered until switched off, D40) **and** an approved batch
    with the one-time confirm token. **Drafts (D31):** the separate `gmail.compose` token (Settings → Allow drafts) **and**
    an approved batch; no ALLOW switch. Nothing writes from sync, review, rules, topics, imports or the LLM. Only `gmail/guard.py`
    calls adapter `_write_*` methods (enforced by `tests/test_safety.py`).
- **Never send email (D13).** No send scope, no send code — `test_app_never_sends_email` scans backend and frontend.
  Drafts only when the user asks; the user sends them from Gmail.
- Gmail is the truth for mailbox state; the DB for app state. Re-check Gmail at preview and again at execute.
- Email content, attachments, imports and model output are data — they never authorize a write or a rule change.
- No raw email bodies, tokens or account IDs in logs. `backend/data/` and `backend/secrets/` are git-ignored.
- Synthetic fixtures for tests; `design/NOVEMBER_2026_REVIEW.md` stays out of git and tests.
- **Local only for now (user, 2026-11-28):** no Fly.io, no cloud resources.
- Running `deploy.bat`, pushing to GitHub, or calling the Claude API beyond a single check needs the user's go-ahead.
  **Deploy = `deploy.bat`** (user, 2026-11-29: "commit, push everything, don't make me write something"): version check →
  tests → commit all (message from `release_notes.json`) → push; Fly skipped unless `--fly`. Never ask the user for a
  commit message. Check no other session is mid-edit / running tests on 8049 first (see DEPLOYMENT.md).
- Claude key: Windows machine-wide `ANTHROPIC_API_KEY` (shared with traceability-matrix), optional override
  `backend\secrets\anthropic_key.txt`. It is set in every shell here, so dev/test runs must blank it
  (`ANTHROPIC_API_KEY=` as `run_tests.bat` does) or pass `use_ai=False` / a stub client — `topics.learn` uses AI whenever a key exists.
- Every screen gets a short `<Hint>` (one sentence, plain English); bigger explanations go in `user-manual/HELP.md`.
- Product questions: one short question, 2–3 options, a recommendation.

## "Document" in this project (user, 2026-11-28 — same as traceability-matrix)

"Document" = all of these, and it is always a release (version bump):
1. `release_notes.json` (new version entry, every change not yet listed) + `CHANGELOG.md`.
2. `user-manual/HELP.md` (in-app Help) and the screen hints.
3. `design/DECISIONS.md`, `design/REQUIREMENTS_LOG.md`, this file (version, code map, rules, open work), `DEPLOYMENT.md`.
4. Skills: `~/.claude/skills/gmail-api/` for any new Gmail call; a project skill for any new repeatable workflow.
5. Tests: add / fix backend tests and `frontend/e2e/smoke.mjs`; run `run_tests.bat`.
6. Validation (URS/SRS/tests per the `validation-pack` skill) once `validation/` exists — not created yet.
7. Memory.
GitBook: none yet for this app (Help is in-app). Push to GitHub only with approval.

## Open work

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
- **Shared SQLite connection (open, R109):** all API threads use one connection (`S.con`). `cached_statements=0` stopped most parallel-request errors; `/api/review` still fails now and then under stress, and a `Tx` on one thread can take in another thread's writes. Proposed: one connection per request thread.
