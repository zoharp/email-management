# Changelog

## Unreleased
- Review card, opened: the email part is now a framed block — Subject header with sender / date line, then the email text in its own roomy box (larger line height, ~78 characters wide); Next / Owner / Why / Already replied below as a labelled list (`.rv-mail`, `.rv-facts` in Review.jsx + styles.css).
- Team addresses (support@, sales@, marketing@, billing@, info@ …) get a small tag after the name in the To picker and the To / Cc lines (R243).
- Shared addresses (support@, sales@, billing@ …) sent by one person for the team ("Prashant from Orcanos") are named after the team ("Orcanos Support") in People and the To picker; existing names fixed at start (R242).
- Review cards: the AI-written title carries a small ✨ AI mark, and the open card labels the real email line "Subject:", so the two are not confused (R241).
- Review cards and each email in a conversation show To and Cc under From, with your own address highlighted ("You"); names from People, long lists show +N more (R240).
- Search box: from:/to: suggestions skip bounce and tracking addresses (HubSpot, bit.ly …) and put names / addresses that start with what you typed first (R238).

## 0.1.104 (2026-12-17)
- **Home → Momentum:** a person's email after you marked the conversation Handled / Trash / Keep latest in the app now opens a new item (before, it stayed counted as closed until your reply).
- Tooling (internal): project skill `.claude/skills/document/` — "document" / "document internal" = checklist brief → one Sonnet agent (ready prompt for this repo's files) → `add_changelog.py` + `release_doc.py` → check.
- Side menu: your email under the logo; each section (Daily / Relationships / Learning) folds on a click, remembered
  per device; the Claude cost box and account facts stay pinned at the bottom; Gmail / Claude status lines removed
  from the menu (the top bar already shows them). Top bar stays in place when scrolling.
- Tooling (internal, no release note): token saving as in traceability-matrix — `tools/add_changelog.py` and
  `tools/release_doc.py` (release without reading the big files), CLAUDE.md area-prefix rule, `design/docs/TOKEN_SAVING.md`.
- Search by question (R238, D112): Search → **Read as a question** Off / Local / AI. "emails from abrams (customer) that
  talk about sandbox last month" → Customer, About, When chips; the rest is searched by words + meaning *inside* the
  filters (meaning now measured on every email in the filter, `semantic.nearest_in`). Local = CRM names + date words, free;
  AI = Claude (Settings → Claude models → *Search questions*, Haiku) reads only the question, reading reused for the same
  question. Cost line under every search + today's AI search spend (Usage source `search`). New filters `to:` and
  `customer:` (name or email domain); the top box suggests people after from: / to: and companies after customer:.
  `smartsearch.py`, `SearchBox.jsx`, `/api/search/suggest`, `test_smartsearch.py`.
- Topic → Conversations (R237): each conversation has a Handled chip — yellow **✓ Handled** button while it is in the Inbox
  (Move to 0. Handled after preview + Approve, as on Insights), grey **✓ Handled** once handled — and a 📝 note (the same R219
  note as Review / the conversation page). `TopicConv` in `Topics.jsx`, `in_inbox` from `topics.facts`; Inbox wins (R216).
- Review cards mark dates in the summary and gist with the date label used in summaries (R236): `dates.js` shared by
  `Rich.jsx` and `Amounts` (`ChargeTag.jsx`); day ranges with *and / to / until* ("18 and 22 December 2026"). Display only — no summary is rewritten.

## 0.1.103 (2026-12-14)
- Release note for the R109 fix (one SQLite connection per API thread, `db.ThreadCon`; code listed under 0.1.91, R235).
  `tests/test_thread_con.py`: a connection per thread, parallel reads while another thread writes.

## 0.1.102 (2026-12-14)
- Documentation only for R215 / R216 (0.1.86): D111, CODE_MAP row (Review Send row `move` + `om-review-send-handled`;
  Inbox wins in `review.eligible`, `actions._targets`, `analysis.py`), OPEN_WORK, memory.

## 0.1.101 (2026-12-14)
- Star types verified live (R234): `users.messages.modify` took `RED_CIRCLE` + `STARRED` (action item 773, Gmail's labels
  read back after the change); the D80 fallback (`star_choices`) was not needed. Help → Gmail stars: reload Gmail, the star
  type must be *In use*. No code change.
- Task notes get the same yellow note style as email notes (`.task-note` in `styles.css`).

## 0.1.100 (2026-12-14)
- R233: a company page of type Prospect marks *Prospects* in the side menu (`Org` sends `om-org-kind`, `App.jsx`
  `orgKind` → `active`). Prospect page: *✓ Now a customer* (kind customer + Since = this year if empty, one PATCH);
  customer page: *↩ Back to prospect*. Since box re-keyed so it shows the filled year.

## 0.1.99 (2026-12-14)
- Search spelling fixes (R232, D110): `spelling.py` reads `messages_fts_vocab` (049, fts5vocab), words in 2+ emails,
  trigram candidates then Damerau distance (1 under 8 letters, 2 from 8), most emails wins; cached per mail count
  (~0.7 s to build on 27k words, ~3 ms a word). Only a word in fewer than 2 emails that starts no common word is fixed.
  Smart: typed OR fixed words; Exact: fixes only when nothing matches as typed. Meaning search uses the fixed words.
  `/api/search` returns `fixed`; Search shows *Also searched for*. Hebrew leading prefix letter also tried without it.
- Ranking: `bm25(messages_fts, 4.0, 1.0, 3.0)` — subject 4, body 1, sender name 3. `test_spelling.py`.

## 0.1.98 (2026-12-14)
- Documentation only for R223 / R224 (0.1.90, 0.1.91): D109 (Gmail decisions = Inbox state; history typed lists, noise
  labels skipped), CODE_MAP rows (sync history, reply Cc line), OPEN_WORK, gmail-api skill (history.list quirks).

## 0.1.97 (2026-12-14)
- Review keeps your place (R225): `sentAndMoved` in `Review.jsx` no longer calls `window.scrollTo(0, 0)`; the
  *Sent to … Moved to 0. Handled.* message is a toast (`#review-sent`, `.toasts.sent-toast` above the shared toasts,
  8 s, ✕). Smoke checks the scroll position stays.

## 0.1.96 (2026-12-14)
- Replies are HTML (R231, D108): `live.build_raw` (send + Gmail drafts) writes multipart/alternative: text/plain =
  `mailhtml.reply_plain` (marks removed, URLs untouched) + text/html = `mailhtml.reply_html` (lines → `<br>`, `- ` lines →
  `<ul>`, `**b**` `*i*` `__u__`, links clickable, escaped). Reply box (`Reply.jsx`): `FmtBar` (B / I / U / • List wrap the
  selection), `pasteFmt` (clipboard HTML → marks via `htmlToMarks`), Send / Save draft boxes render `fmtShow`.
  `test_drafts.py` (`test_reply_formatting_becomes_html`, threaded test checks both parts).

## 0.1.95 (2026-12-14)
- To / Cc company logo + colour (R230, D107): `GET /api/orgs-for-emails?emails=` → per address `kind` (internal = own
  domain or internal org; customer = org kind `customer`; else other) + `id`/`name`/`logo` when a company matches (person's
  `org_id` first, else `org_domains`, free mail skipped). `RecipLogo.jsx` (`useOrgsFor` cached per address, `OrgMark`,
  `Addrs`, `recipClass`) on `RecipientInput` chips, Reply To/Cc line, Send box, Review draft line; CSS `.k-internal/customer/other`.
  `test_api.py`.

## 0.1.94 (2026-12-14)
- Update resumes where it stopped (R229): `run_update` notes each conversation read in `update_progress` (migration 048,
  keyed by the start cursor); a stopped run (restart, error, slow-down) skips those on the next run unless Gmail history
  shows them changed again. The cursor still moves only at the end. `test_update.py`.

## 0.1.93 (2026-12-14)
- Home Momentum (R228, D106): `home.momentum` (`/api/home/momentum`, 180 days, ~0.3 s on the live DB) gives per day new /
  closed / open-at-day-end items = open tasks + conversations waiting for me (a person's non-bulk email after my last
  reply, kept threads); a thread with any task counts only as the task. Close = task Done/Canceled `updated_at`; my next
  email; an app Handled/Trash/latest/reply action; archived in Gmail = closed the day it came (no date). `HomeMomentum.jsx`
  (SMA / EMA / MACD / weekly candles, as traceability-matrix `defectMomentum.jsx`), ＋ Add chart + period in localStorage
  `om-home-momentum`, grid `.homecharts.momcharts`. `test_home.py`, smoke (2 charts, add, ×).

## 0.1.92 (2026-12-14)
- Inbox first (R227, D105): `sync.inbox_first` puts the changed conversations still in Gmail's Inbox in Review's period
  first (one `in:inbox after:` list, Gmail's newest-first order), then the rest newest first (history is oldest first).
  Phases *Inbox, … first* → *Your Inbox is up to date · now the other changes*. Period = `first` in `POST /api/sync`
  (`syncBody` in `lib.js`: Scan now, Review / Home quick update), kept in `SyncJob.first_days` for automatic updates
  (default today). A failed list keeps newest first. `test_inbox_first.py`.
- Dev docs: `CLAUDE.md` cut from 58 KB to 8.5 KB; code map, open work, version history, handover moved to `design/docs/`
  (token saving, as in traceability-matrix). Feature memories moved to `projects_index.md`.

## 0.1.91 (2026-12-11)
- Reply box Cc (R224): the *Cc* box (was *Add Cc*) lists the whole Cc line: Reply all's people + added ones, as chips.
  Removing one of Reply all's people keeps the line as typed (`ccEdit`, `useNav('ccline:')`) and sends `reply_all: false`
  + `extra_cc` = the line, so `actions.reply_payload` needs no change; Reply / Reply all resets it. `Reply.jsx`.
  Smoke (phone + desktop): `t-today-kestrel` Reply all shows Rami in Cc, removed = not in the Send box To / Cc.
- Inbox check on every update (R226): `sync.recheck_inbox` lists Gmail's Inbox (`in:inbox`, one cheap list) and reads
  again every saved conversation still marked Inbox that Gmail no longer has there, so mail handled in Gmail before
  0.1.90 (or skipped by history) leaves Review / Home. Fake adapter supports `in:inbox`. `test_update.py`.
- Random *Internal Server Error* on Review / Home when the app opens or a scan runs (R109): live mode gives each
  API thread its own SQLite connection (`db.ThreadCon`, `S.con`); 30 parallel calls on a DB copy all pass.

## 0.1.90 (2026-12-10)
- Only mail still in the Inbox (R223): `sync.changed_thread_ids` reads Gmail history `messagesAdded`, `messagesDeleted`,
  `labelsAdded`, `labelsRemoved` as well as `messages` (Gmail says `messages` can miss changes), so archive / Trash /
  0. Handled done in Gmail always reaches the saved labels. A conversation deleted forever in Gmail (404 on update) loses
  its INBOX label here. Home does the quick update on open (as Review, R148) and reads its lists again on `om-synced`.
  Label changes that are only UNREAD / IMPORTANT / CATEGORY_* are skipped (`_noise`): no re-read for every email opened in
  Gmail. Home reads its lists first, then starts the quick update, and retries once if a read fails (R109 clash).
  Tests: `test_update.py` (typed history lists, deleted for good).

## 0.1.89 (2026-12-10)
- Help → Reply: how *Write with AI* reads the instruction (you speaking to them, language of the instruction, one
  sign-off, *AI note to you*), for R218 (shipped in 0.1.86). D104. Smoke: the draft box is `dir="auto"`, no AI note
  from the template.

## 0.1.88 (2026-12-10)
- Review topic chips (R179) moved onto the *Order by* line, on the right (R222): `.review-bar` wraps the order row and
  `TopicFilter`; the *Topics* label is gone, the ⓘ hint sits after *Hide all*; chips 13px / 30px high. Phone: they wrap
  to the next line. `Review.jsx`, `styles.css`, Help, smoke.

## 0.1.87 (2026-12-10)
- Review: the *N conversations with a task marked Done* line opens the list of them (R221): subject (opens the
  conversation), sender, date and *Task ✓ title* (opens the task); click again to close. `doneOpen` in `Review.jsx`,
  `.done-list` in `styles.css`, smoke, Help.

## 0.1.86 (2026-12-10)
- Note on an email (R219): 📝 on a Review card (next to the topic ＋) adds a short note, shown in yellow on the card
  and on the conversation page (📝 Add note there too); Edit / Remove. One per conversation, app only (047
  `thread_notes`, `notes.py`, `/api/thread-notes`, `NoteTag.jsx`). `test_thread_notes.py`, smoke, Help.
- AI reply drafts are more faithful (R218): the instruction is Zohar speaking to them, so *please update* asks them and
  never turns into *I'll update*; the reply is in the language of the instruction unless a card says otherwise; one
  sign-off only (`drafts.parse` also cuts a second one); the AI's note to Zohar comes back in `<note>`, shown under the
  draft as *AI note to you (not in the email)*, never inside the email. Draft boxes are `dir="auto"` so Hebrew reads
  right to left. `test_drafts.py`.
- Links found in mail leave out the user's own signature links (R217): `links.my_links` = links at the end of
  5+ of the newest 300 sent emails (live: Calendly, the Orcanos LinkedIn page) + the home page of the domains the user
  sends from; dropped from conversation, company and person links, also when quoted. `test_links.py`.
- Review *Draft reply* sent from the check window: own **Move to 0. Handled after sending** box per email (R215).
- An email moved back to the Inbox in Gmail shows on Review again, even with the 0. Handled label still on it (R216).
- Topic page: the **Emails** tab is now **Conversations** (its count was conversations, the topic card says emails); the
  list header shows both, e.g. *3 conversations · 29 emails*. Help + smoke check updated.

## 0.1.85 (2026-12-08)
- **Data sources** (R214, D102): a library of web links with a name, the user's description and Claude's search
  description + keywords. `datasources.py` (046 `data_sources`, `data_source_uses`): `save` (one row per address,
  `url_key`; from a conversation keeps `context` = the email line around the link + `found_subject`), `update`, `delete`,
  `use` (counted, remembered with the conversation), plain `search` (every word must match; name > descriptions /
  keywords > address > email line; no words + a conversation = its sources first, then the subject's words, then most
  used), `describe` (feature `source_describe`, Haiku, structured output, no tools, email line as data, the link is never
  fetched; `ai_usage` source `source_describe`). `/api/data-sources` GET (`q`, `gid`) / POST, `/keys`, `/{id}` GET / PATCH /
  DELETE, `/{id}/use`, `/{id}/describe` (`auto` = only under the daily limit). Frontend: `DataSources.jsx` (`SourceMark`
  ＋ Source / ✓ Source on every `Links.jsx` row, `SaveSource` dialog, `SourcePicker`, `SourceTag` 🔗 Data source in the
  reply box and the forward note of `Reply.jsx`, text goes in at the cursor or in the starter's empty lines),
  `screens/Sources.jsx` (`#/sources`, side menu Learning → Data sources). `test_data_sources.py`; smoke checks (reply box
  search + Add, Data sources screen).
- **Fix: Formatted showed nothing for Outlook emails.** `mailhtml.clean` removed `<![endif]-->` whole, so the comment Outlook
  opens with `<!--[if gte mso 9]>` never closed and the rest of the email was dropped. Now only bare `<![if …]>` /
  `<![endif]>` are removed. `test_mailhtml.py::test_outlook_email_is_not_lost_in_its_comments`.

## 0.1.84 (2026-12-08)
- **Links found in mail** (R213, D101): `links.py` reads every http(s) link from the saved text (own part from `body_text`,
  quoted / forwarded from `message_quotes`), credits the first writer, unwraps Outlook safelinks / Proofpoint / Cisco
  secure-web / google.com/url, drops unsubscribe / tracking / pictures; a link in 3+ emails or a social page = `footer`.
  `/api/threads/{gid}/links`, `/api/orgs/{oid}/links?days=`, `/api/people/{pid}/links?days=` (default 30, 0 = all time).
  `Links.jsx`: `ThreadLinks` in the conversation summary (`Brief.jsx`, also when there is no summary),
  `LinksBox` on the company page (narrow column) and person Overview, 📌 = Key facts & links. No Claude.
  `test_links.py`; smoke check on the person page.

## 0.1.83 (2026-12-08)
- Company page (customers, prospects): People tab and *One page* list get **Status** (Active / Not active) and **+ Add
  note** per person, a Status filter on the tab; `org_detail` returns `active` (`PeopleTable`, `PersonRow` in `Crm.jsx`;
  `test_cards.py::test_company_page_people_carry_status_and_note`) (R212).

## 0.1.82 (2026-12-08)
- A *Remind me* task marked **Done** closes its reminder (open → done); Open / Waiting opens it again, Canceled leaves it
  (`reminders.task_status`, called from `PATCH /api/tasks/{id}`) (R211).

## 0.1.81 (2026-12-08)
- Versions (*Version 0.6.11.494*, *v2.3.1*, *0.6.11*) and custom field codes (*CS444*) marked grey in summaries, key facts
  and briefs (`VER` in `Rich.jsx`, `.ver`) (R210).
- Playbook → **Text marks** (`TextMarks.jsx`): every mark with what it finds and a live example, from `MARKS` in `Rich.jsx`.
  Smoke check added.

## 0.1.80 — 2026-12-08 — A rule can add mail to a topic

- **R209.** ＋ Rule (`RulePanel` in `Review.jsx`) has *Add to topic*: `assistant.rule_from_card` takes `topic` (a key) →
  plan step `{do: topic, value: topic id, title}`; `act` adds the conversation to `topic_threads` unless it is already
  there or was taken out (`excluded=1` stays); `undo` deletes the row it added. 045 rebuilds `assistant_actions` so
  `kind` may be `topic`. `lib.js` reloads topic labels after assistant calls. `test_card_rule.py`.

## 0.1.79 — 2026-12-08 — Whole dates and all money marked in summaries

- **R208.** `Rich.jsx` `DATE`: weekday, day range (*Jan 19-20, 2027*, *19-20 Jan*), year and time are part of the date
  label. `ChargeTag.jsx` `AMT`: K / M / million, a period (*/yr*, */month*, *per year*, *one-time*) and a bare *15K one-time*
  are money. `amounts.py`: `RULE` (amounts in full, dates in full) in every summary prompt (brief, Review summary,
  customer, person, deal, topic); `full()` writes *19K EUR* as *19,000 EUR* on save (only next to a currency: *30K users*
  stays) — also on key facts from an analysis; `fix_saved()` once at start over all saved summaries (settings
  `amounts_fix_v1`, no Claude call). `test_amounts.py`.

## 0.1.78 — 2026-12-08 — Deal tab for prospects

- **R207, D100.** `deals.py` + `org_deals` (044): deal summary of a prospect (stage, structure, terms now, terms history,
  open points, next step) from the *deal lines* of all its conversations (own + its domain in From / To / Cc), quoted
  history cut; changed conversations only, like the customer summary. Feature `deal_brief` (Sonnet). `/api/orgs/{oid}/deal`
  GET / POST, `/api/deals`. `DealBrief.jsx`: **Deal** tab on prospect pages (One page: under the Card), *Deal history for
  all* on the Prospects list. `test_deals.py`. Filled live for the 11 prospects (11 calls, $0.12).

## 0.1.77 — 2026-12-07 — Topic page checked end to end

- **R206 (R201, R204).** `smoke.mjs`: new topic page block (tabs, Ask the AI save, Key facts box, ＋ Add task,
  wizard ＋ New prompt, Pick key facts when a result exists); the older Northbeam topic steps click the **People** and
  **AI wizard** tabs (the page has tabs since 0.1.72). Smoke on a fresh server (port 8063): 506 checks passed; the run
  stops at the known side panel Tasks step (one open task per conversation, open in CLAUDE.md) and *phone: releases*
  fails (desktop passes; not looked into).
- Backend: all tests pass (`test_topic_page.py` 11).

## 0.1.76 — 2026-12-07 — AI drafts don't repeat what they wrote
- `drafts.SYSTEM`: never restate what the sender wrote (dates, plans, decisions), add nothing not asked for, short
  instruction = short reply (R205). Seen on a reply to a demo confirmation that repeated the date and her plans.

## 0.1.75 — 2026-12-07 — From an AI analysis to key facts and fields

- **R204, D99.** AI wizard result → readable items. `topic_extract.py`: `suggest` (Claude, feature `topic_facts`, Sonnet,
  `<analysis>` as data, `<kept>` lines left out, ≤ 12 lines, nothing saved) / `plain` (bullets + table rows, heading and
  divider rows skipped, no AI) / `questions` (prompt `##` headings → Ask the AI lines).
  `POST /api/topics/{key}/analyses/{aid}/facts` · `POST /api/topics/{key}/analyses/{aid}/questions`.
- `Topics.jsx`: `AnalysisActions` (📌 Pick key facts, Use these questions in the Summary), `PickFacts` (tick, edit,
  Keep N → `addFacts` in `KeyFacts.jsx`), `PinMd` (📌 on every `li` and table row of a result).
- Ask the AI **fields**: a line of ≤ 4 words with no `?` renders as a label → value table (`.tfields`) at the top of the
  topic summary; `instructions_block` asks for just the value on such lines.
- Usage label `topic_facts` (*Key facts from an analysis*), Settings → Claude models entry. `test_topic_page.py` (+5).

## 0.1.74 — 2026-12-07 — Send from Review goes through the one send step

- **R203 (R192, D98).** `approveSend(out)` exported from `Reply.jsx` is now the only `/send/approve` call in the frontend;
  the Reply box `sendNow` and the Review Send row `sendOne` both use it. `test_safety.py::test_sending_has_exactly_one_path`
  passes again without changing the test (518 backend tests pass).

## 0.1.73 — 2026-12-07 — Phones and addresses stand out

- R202: `Contact.jsx` (`PHONE`, `ADDRESS` patterns; `Phone`, `Address`, `ContactText`): phone numbers (purple, phone icon,
  `tel:` link) and street addresses (purple, pin icon, map icon → Google Maps search) in `Rich` (all summaries, key facts,
  topic page), `Amounts` (Review card gist / text) and the person page Contact box (phones + signature address).
  Dates (2026-11-19), plain numbers and standards are not taken for phones. Smoke: key fact with an address + phone. Decision D97.

## 0.1.72 — 2026-12-07 — Topic pages like company pages

- **R201, D96.** Topic page (`TopicPage` in `Topics.jsx`) in tabs: Summary · Emails · People · Tasks · AI wizard · Full
  brief (`useNav('tab')`). Summary = **Ask the AI** (`Instructions`, `topics.instructions`, migration 043) + `TopicSummary`
  (from `brief_json`, `Rich` marks, `Cites` [n] links, `KeepPin` 📌, `OpenItems`) · narrow column: `KeyFacts topic=`,
  Facts, open tasks.
- `topics.TopicBrief`: `for_me`, `answers` (one per instruction line), `key_dates`, `money`, `PersonRole.contact`, all
  with defaults so old briefs still read. `instructions_block` puts the user's lines in `<instructions>` before `<emails>`.
  `render` adds For you / Your questions / Key dates / Money.
- Key facts on a topic: migration 043 rebuilds `key_facts` with `topic_id` (one owner CHECK, cascade on topic delete);
  `keyfacts.OWNERS`; `/api/key-facts?topic=`.
- **＋ Add task** on the topic (`TopicTasks`): `POST /api/tasks` + `POST /api/tasks/{id}/topics`.
- AI wizard: **＋ New prompt (write your own)…** in the prompt list + hint; new default prompt *Contract, lease or renewal*
  (`wizard.DEFAULT_PROMPTS`, `contract`, Personal; added at the next start).
- `test_topic_page.py` (6).

## 0.1.71 — 2026-12-07 — Review drafts learn too

- **R200 (R198, D94).** Review *Draft reply* rows: `/drafts/write` gets `mode` = `lastAiMode()` (the Reply box choice,
  `om-draft-mode`); each row's `request_id` kept in `preview.rids` (and in `edits[id].rid` across Back); `keepFinal`
  (exported from `Reply.jsx`) posts the approved text (`draft`) in `doRun` and the sent text (`sent`) in `sendOne`.
- Help: Reply drafts → Review paragraph.
- Known: `test_safety.py::test_sending_has_exactly_one_path` fails since R192 (0.1.65): `Review.jsx` has a second
  `send/approve` call (the Send row's own Send now). Needs the user's decision: allow it in the test or route it through
  `Reply.jsx`.

## 0.1.70 — 2026-12-07 — Rules on words in the email text

- **R199, D95.** Playbook → Sender rules: new **Text contains** rule (words in the subject or the email text), with an
  optional **Only from** sender. It is for SMS adverts forwarded to email: one sender for every SMS, so only the words
  tell an advert apart. Order: text + sender > email > domain > subject > text alone. Saved junk has no text, so the
  Gmail preview is checked instead. Migration 042 rebuilds `sender_rules` (`match_type` 'text', `sender`). A domain
  typed as a link or an address is cut down to the domain. Export / import: `- text[sender.com]: words -> trash`.

## 0.1.69 — 2026-12-07 — AI drafts improve your text and learn from your comments

- **R198, D94.** Drafts: the prompt no longer says *follow his instruction exactly*; the instruction (or his rough
  draft) is his intent. `drafts.MODES` **improve** (default) / **polish**, chosen per draft (`mode`, select in `ReplyBox`,
  `localStorage` `om-draft-mode`). The Playbook page `guide` (*Email writing guide*) goes into every draft in `<guide>`.
- `drafts.revise` + `POST /api/drafts/revise`: a comment rewrites the current text (with the user's edits), saved as a
  child row (`parent_id`, `comment`). `drafts.final` + `POST /api/drafts/{id}/final`: the text sent / saved to Gmail
  drafts (`final_text`, `final_how`), posted by `ReplyBox` after Send now / Save draft.
- `writing_coach.py`: `waiting` (comments + edits not yet read), `suggest` (Claude structured output, feature `coach`,
  usage source `coach`; drops a change whose old line is not in the guide), `decide` (accept / edit / reject; add goes
  under *Learned from your comments*; guide saved through `playbook.save_page`, revisions kept), `maybe_auto` (5 new,
  under the daily limit, after a final). `/api/writing-guide` GET / PUT, `/suggest`, `/suggestions/{id}`.
- Migration 041 (`draft_requests` columns, `guide_suggestions`). Playbook tab **Writing guide** (`WritingGuide.jsx`).
  `playbook.page` / `save_page` (used by `PUT /api/playbook/pages/{key}`, which now refuses an unknown kind).
- `test_writing_coach.py`; smoke: Improve / Polish switch, Writing guide tab. Live: the user's
  *Orcanos_Email_Writing_Guide.md* loaded as the guide (version 1).

## 0.1.68 — 2026-12-07 — Key facts: money, dates and regulations stand out

- **R197.** Key facts & links lines go through `Rich` (money `.amt`, dates `.dchip`, names). `Rich.jsx`: new `REG` group
  (ISO / IEC / EN numbers, 510(k), 21 CFR, MDR / IVDR / MDSAP, PMA, De Novo, CE mark, FDA, HIPAA, GDPR, SOC 2, Part 11,
  Stage 1 / 2 audit, submission, clearance, certification, notified body) → `.reg` (green), in every summary too; `MONTH`:
  a full month name alone (not May) and Q1–Q4 (+ year) as a date. Smoke check on the person page.

## 0.1.67 — 2026-12-07 — Review cards show the attachments
- Review card (open): files of every email in the conversation, newest first, with Open online / ⬇ Download
  (`CardFiles` in `Review.jsx` → `Attachments.jsx`); `review.recommend` returns `attachments`
  (`[{message_id, from, ms, files}]`, `files` None = not known yet, read from Gmail when shown). 📎 N on the From line (R196).
- `test_attachments.py::test_review_card_lists_the_files_of_every_email`; demo PDF on the Kestrel *Renewal signed* email
  (`fixtures._attach_pdf`); smoke checks 📎 1 and the file link on the open card (phone + desktop).

## 0.1.66 — 2026-12-07 — Key facts & links on people and companies

- **R195, D93.** *Key facts & links* box on the company page (narrow column, both layouts) and the person Overview:
  one line each, a link has a one-line description that is the link text (`040_key_facts.sql`, `keyfacts.py`,
  `/api/key-facts` GET / POST / PATCH / DELETE, `KeyFacts.jsx`). Add, edit, move up, copy link, remove with Undo; a link
  pasted into the text box moves to the link box. 📌 (`KeepPin`) on Customer summary *Key facts* and What to know *Things
  to know* keeps the line (`from_text`: `keyfacts.split` takes the first link out). Lines go into `<cards>` for Write the
  draft and My assistant (`cards._facts`). People merge keeps them. `test_key_facts.py`, smoke check on the person page.

## 0.1.65 — 2026-12-07 — Review: Reply all, add people, send instead of a draft

- **R194.** Document: release 0.1.65 (R192); D92 (People grid note = the person's About); CLAUDE.md code map row for the
  People grid; memory.
- **R192.** Review → Draft reply: Reply / Reply all, ＋ Add people (Add To / Add Cc), and *Send and move to Handled* instead of a Gmail draft. Send rows stay out of the batch: each gets its own **Send now** in the check box (D70), then moves to 0. Handled (`moveAfterSend`, shared with the Reply box). Smoke check added.

## 0.1.64 — 2026-12-06 — Hints stay: a small ⓘ next to the title

- **R191.** `Hint` in `App.jsx` is no longer a dismissible banner: a ⓘ button (`.hint-i`) that opens a white card
  (`.hint-card`, `role="tooltip"`) on hover / focus, and stays open on click / tap until a click outside or Esc. No
  `om-hint-*` keys any more; Help's *Show all hints again* removed. Page hints moved inside the `<h1>` (Home, Review,
  Activity, Release notes, Settings, Search, Playbook, Topics, Customers / Prospects, People, People dashboard, person,
  company, Knowledge, My assistant, Claude usage, conversation); several hints on one page merged into one card
  (`.hp` paragraphs). Section hints (Insights tabs, Tasks, Coming up, Playbook tabs, Claude models) stay as an icon
  beside their section. Smoke: icon on Review, card on hover (desktop) and tap, Claude models card on hover.

## 0.1.63 — 2026-12-06 — People: status and notes from the list

- **R189.** People: **Status** (Active / Not active) changed from the grid and the person page (039 `people.active`,
  `PATCH /api/people/{id}` `active`), Status filter (`/api/people?status=active|inactive`), *+ Add note* / *Edit note* on
  each grid row (writes the person's About `notes`). Test in `test_cards.py`; smoke checks the grid status, filter and note button (R190).

## 0.1.62 — 2026-12-06 — A person's page in tabs, details from their signature

- **R188, D91.** `signatures.py` (038 `person_signatures`, `people.phone_src` / `role_src`): plain signature reader over
  the newest 20 emails a person wrote in kept conversations; quoted history cut, block found after a sign-off / `--` /
  their full name; title, company, phones (mobile / office, no fax, no zip / date), other emails (no inline-picture ids,
  no own-domain addresses), website (no tracking / calendar links), address, LinkedIn. Fills phone / role when empty or
  from a signature before; typed (`'user'`) never replaced. Only external people you have written to (To / Cc of sent
  mail). After every scan (`syncjob.py`) and on opening a person. Dry run on the live DB (read-only): 138 of 296 people
  get something, 92 a role, 102 a phone.
- `person_brief.py` (`person_briefs`): Claude "what to know" (who, for me, things to know, open items, recent, topics)
  from a year of conversations + the signature; like the customer summary (D86): first one on open under the daily
  limit, then only changed conversations. Feature `person_brief` (Sonnet), usage source *Person summaries*.
  `/api/people/{pid}/brief` GET / POST.
- Person page (`People.jsx`): tabs Overview (Contact card + What to know + Card + With you), Card, Web profile,
  Conversations, Activity, Edit. Tab kept in the URL state (`useNav('tab')`).
- Tests: `test_signatures.py` (6). Smoke: person opens on the contact card, six tabs, edits on Edit, Write profile on Web profile.

## 0.1.61 — 2026-12-06 — Company page: real tabs and a People table

- **Company page tabs (R186):** `.tabbar` (underline, count in a `.n` badge) instead of pills.
- **People tab = a table (R186):** `PeopleTable` in `Crm.jsx`: Name (+ VIP), Role, Email, Type, Emails, Last contact,
  Mark / Unmark VIP; click a heading to sort (empty values last), find box over name / role / email / type, *N of M with a
  role*; sort and find kept by Back (`useNav` `psort`, `pq`). One page keeps the short list. Frontend only (data already in
  `/api/orgs/{id}`). Phone / LinkedIn columns not added yet (need the backend). Help + smoke check.

## 0.1.60 — 2026-12-06 — Prospects: hint and Help

- `Hint id="prospects"` on `#/prospects` (above the shared `orgs` hint). D90. Smoke check for the Prospects menu (R184) (R185).

## 0.1.59 — 2026-12-06 — Prospects in the side menu

- Side menu Relationships → **Prospects** (`#/prospects`): `Orgs` with `start="prospect"` (title *Prospects*), keyed apart from Customers so the filter resets; breadcrumb name in `nav.jsx` (R184).

## 0.1.58 — 2026-12-06 — Summary marks: checked every release

- **Smoke test (R182):** a written conversation summary (the brief request answered by the test, no Claude) shows
  *Nov 2026* as `.dchip`, *$21,690* as `.amt`, *Amita* as `.who`; ✕ strikes out an open item, kept after reload, ↺ brings it back.
- **D89:** where the highlighted names come from and why strike-outs are per browser (R176).
- Help → Conversation summary: the marks and ✕ / ↺ on open items (written with R176).
## 0.1.57 — 2026-12-06 — Smaller quick buttons, symbols fixed, company page tabs

- **Review: smaller ✓ Handled / 🗑 Trash (R181):** `.rv-quick` 28 px high, 12 px text (was 40 / 13).
- **Fixed: broken symbols on Review (R181):** `Review.jsx` and `actionJobs.js` had been rewritten through Windows
  PowerShell `Get-Content` / `Set-Content`, which read UTF-8 as ANSI: every ▾ ＋ → · showed as `â–¾`-style text. Bytes
  restored exactly (49 characters). New `test_encoding.py` fails on such text or a UTF-8 BOM in `frontend/src`,
  `backend/app`, `user-manual`.
- **Company page: One page or Tabs (R180):** a switch at the top right of a company's page; Tabs = Summary, Emails,
  Tasks, People (with counts); the choice is kept per browser (`localStorage` `om-org-layout`), the tab by Back. Help + smoke check.

## 0.1.56 — 2026-12-06 — Topic chips: hint

- **Review topic chips (R179):** hint `review-topics` (shown when the cards have 2+ topics): click hides / shows, Hide all
  then one = only that topic. Smoke check: a chip click hides and survives a reload, *Show all* brings the cards back.
  Requirement renumbered R177 → R179 (R177 was also used for Help → Review in 0.1.54).

## 0.1.55 — 2026-12-06 — Topic chips on Review, clearer summaries, customer tag on tasks

- **Smoke test (R178):** checks the customer tag (R168) in Search and that it opens the customer page with its summary;
  the task-note step clicks *Add note* or *Edit note* (a task made from a Review card starts with a note: the step had
  failed in every run since 0.1.42).
- **Tasks: clickable customer tag:** the task's company shows as a 🏢 tag next to its topics (click = the company page),
  instead of plain text; not shown twice when the email's customer tag is the same company.
- **Review: show / hide topics (R179, logged as R177 at release):** a *Topics* row of small chips (topic colors, card count, most first, 6 then
  *+N more*). Click a chip to hide its cards, again to show them; *No topic*, *Show all*, *Hide all*. Remembered on this device.
- **Summaries mark dates, money and names; open items can be struck out (R176):** conversation and customer summaries
  show dates as a date label (`.dchip`), money as on Review cards (`.amt`), people's names highlighted (`.who`; names
  from new `names` in `/api/threads/{gid}/brief` and `/api/orgs/{id}/brief` + owners of open items + People / Timeline).
  Each open item has ✕ → line struck out, ↺ brings it back (`localStorage` `om-done-org-<id>` / `om-done-thread-<gid>`).
  `frontend/src/Rich.jsx` (`Rich`, `OpenItems`).

## 0.1.54 — 2026-12-06 — Help: what Review shows

- **Help → Review (R177):** every card is still in the Inbox (`review.eligible`: an incoming email in the dates, label
  `INBOX`, not *0. Handled* / Trash / Spam); labels are per email, so new mail in a handled conversation brings the card
  back; *Already Replied* cards are unmoved mail; *N in Inbox* = `older_inbox + 1`, shown when more than one. Docs only.

## 0.1.53 — 2026-12-06 — Sales hints, phone fix

- **Sales hints (R175):** `<Hint id="review-sales">` on Review (only when a card has *💼 Sales?*) and
  `<Hint id="topic-sales">` on the Sales topic page (`Topics.jsx`, by name): it fills itself, Take out is final.
- **Phone: Review cards no longer scroll sideways** (found while releasing 0.1.50): with ✓ Handled / 🗑 Trash (R163) the action
  menu + ▾ stuck out 33 px; `.rv-act` wraps and the menu may shrink under 640 px (`styles.css`).

## 0.1.52 — 2026-12-06 — To me or Cc on every email

- **To me / Cc (R173, D88):** a tag on every listed conversation (inside `TopicTags`, `RoleTag.jsx`, map `/api/thread-roles`)
  and on each email in a conversation (`my_role`): *To me*, *Cc* or *Group* (neither: list address / Bcc). Review and Home:
  a question or follow-up where you are only in Cc / a group is one priority lower unless VIP; same priority sorts To first.
  `recipients.py` (my addresses = mailbox + `MY_EMAILS` + every address I sent from), `test_api.py` (4).

## 0.1.51 — 2026-12-06 — Hints on saving Claude cost

- **Hints on Claude cost (R172):** `<Hint>` on Claude usage (`usage-save`: Daily limit, cheaper models, what is never
  summarized), Settings → Claude models (`models`: Haiku / Sonnet / Opus), Review (`review-cost`: plain summary for
  newsletters, invites, junk, Trash / Handled cards). `UsageTile` shows *Daily limit reached* (`/api/usage/tile`
  `daily_limit`).

## 0.1.50 — 2026-12-06 — Customer summaries, Sales topic, cheaper Claude, quick Handled / Trash

- **Topics on tasks (R170):** every task shows its topics: the email's topics (and customer), or for a task with no email
  the topics kept on the task (migration 037 `task_topics`). **＋ Topic** opens *Add to topic*: with an email it files the
  conversation (as on the email); without one, `POST /api/tasks/{id}/topics` keeps it on the task (`key`, or a new
  `title` + category / icon / words; `remove`). A topic's page lists its **Tasks** (`_topic_tasks`: on the task or on a
  conversation in the topic). `test_task_topics.py`.
- **Topic labels on the right, on every list (R170):** as on Review cards: Tasks (with a dashed **＋** before the date), Home
  (tasks, reminders, important emails), Coming up, Insights (header row), Search, company History, person Conversations
  (`.with-tags` / `.wt-side` in `styles.css`).
- **Cheaper Claude models by default, with hints (R169, D87):** Review card summaries start on **Haiku 5.5**, the
  Conversation brief on **Sonnet 5.5** (Topic briefs stay Opus). Settings → Claude models: a note per model (what it is
  good at, price) and per feature (what it does, how often, which model fits: `models.HINTS`), *(recommended)* in each
  menu, *Recommended: …* when another model is picked. Only users who never picked a model move. `test_models.py`, smoke.
- **Customer tag + customer summary (R168, D86):** 🏢 *Customer* tag on every conversation list (Review title row, Home,
  Insights, Search, Tasks, company History), click → the customer's page. Found by the conversation's company, a customer
  address in To / Cc, or the customer's name in the subject (`customers.py`, `/api/thread-customers`, `CustomerTag.jsx`).
  **Customer summary** written by Claude from the customer's conversations of the last year (their conversation briefs
  when there are some): on the customer page and under the conversation summary on Review cards; only changed
  conversations are read again (migration 036 `org_briefs`, `/api/orgs/{id}/brief`, `CustomerBrief.jsx`,
  `test_customers.py`). New Claude model choice *Customer summary* (Sonnet).
- **Claude costs less (R167, D85):** Review card summaries skip junk, newsletters / notices, meeting invites
  (`summaries.low_value`) and cards set to Trash / Handled; the conversation summary writes itself on open only for 3+
  emails that are not automatic mail, otherwise **Summarize with Claude** (`click` on `POST /api/threads/{gid}/brief`,
  `auto` / `can_ask` / `why_not` on GET); a *Thanks!* / *OK* reply no longer rewrites it; briefs shorter (fewer bullets,
  facts, timeline) and long emails cut at 6,000 characters. **Daily limit** (default $1, Claude usage → *Daily limit*,
  `/api/usage/daily-limit`, `ai_usage.auto_ok`): at the limit card summaries, briefs on open and My assistant stop until
  tomorrow; clicks still run. Tests in `test_summaries.py`, `test_brief.py`, `test_ai_usage.py`.
- **3-month line on Review cards (R166):** `YearLine.jsx` after *N days ago*: today on the right, a dot where the email is,
  coloured by age; older than 3 months = hollow ring on the left.
- **Sales finder (R165, D84):** `sales.py` + migration 035 `sales_marks`. After every scan and when Review opens, conversations
  about selling to new customers (prospect / lead, pricing or a quote you sent, a demo you offered, a demo / price they asked
  for, the card summary) are linked to the *Sales* topic; less clear ones show **💼 Sales? Add** / ✕ on the Review card
  (`SalesAsk`, `POST /api/sales/{gid}`). Existing customers are only suggested. Not sales / Take out is never undone.

- **Quick Handled / Trash on Review cards (R163):** ✓ Handled and 🗑 Trash next to the action menu move the conversation
  at once (one-item batch: `/actions/preview` → `runActions`, `quickAction` in `actionJobs.js`), no tick / approve step.
  Hidden while it runs; the Done toast has Undo (D78). Grey when live Gmail changes are off.

## 0.1.49 — 2026-12-06 — Payment amounts and cards found, attachments open online

- **Payment emails with a stub text part (R161, D82):** Stripe-style invoices (Supabase) send a text/plain part holding
  only the subject; the parser always took plain, so the saved text was the subject and no 💳 charge was found (1,808
  saved emails). `gmail/parse.py` `_stub`: the HTML text wins when the plain part is only the subject, or under 300
  characters and the HTML text is over 3× longer. Migration 033: a saved text shorter than Gmail's preview is replaced by
  the preview (search index too). 034 `reread_threads`: kept conversations of the last 60 days with such an email are
  read again from Gmail (read-only) by `sync.apply_rules` at the next update, and their charge found again (card).
  `charges.RULES` 3 (last 60 days read again once). `test_stub_body.py`.
- **Amounts highlighted (R161):** money in the Review card gist and summary is bold on light blue (`Amounts` in
  `ChargeTag.jsx`, `.amt` in `styles.css`).

- **Open attachments online (R160):** each file under an email has **Open** (its name, new tab) and **⬇ Download**.
  PDF / pictures open as they are; Word (.docx), Excel (.xlsx), PowerPoint (.pptx), CSV, HTML, an attached email
  (.eml), calendar invites and other text open as a read-only page built on the server (`attachments.kind` /
  `preview` / `page`, stdlib only: zipfile + XML, `mailhtml.clean` for HTML). Page served with a CSP `sandbox` (no
  scripts, `default-src 'none'`), so no file runs as the app. Anything else gets a *can't show* page with Download.
  `GET /api/messages/{id}/attachments/{part}/view`; `Attachments.jsx`, `styles.css`; `test_attachments.py`.

## 0.1.48 — 2026-12-06 — Take a conversation out of a topic

- **Remove in Add to topic (R158):** a topic the conversation is already in shows **Remove** next to *Added ✓*
  (Review cards, conversation page, Coming up). Same call as *Take out* (`POST /api/topics/{key}/threads` with
  `remove: true` → `excluded=1`), so the topic's words don't bring it back; **Add** puts it back. `AddToTopic` in
  `Topics.jsx`; `test_thread_topics.py` (labels map), smoke step on the conversation page.

## 0.1.47 — 2026-12-06 — Today's mail stands out

- **Today highlighted (R157):** on Review cards and Home *Important emails*, the *today* label (newest Inbox email arrived today, Eastern Time) is bold on a yellow background; *yesterday* / *N days ago* stay plain. `.agoToday` in `styles.css`, used in `Review.jsx` and `Home.jsx`; smoke check in `smoke.mjs`.

## 0.1.46 — 2026-12-06 — Attachments, task to Handled, replies keep the conversation

- **Tasks: last email date (R155):** a task on a conversation shows *Last email Dec 2 (4 days ago)* after the subject (hover = time). `/api/tasks` returns `thread_last_ms` (`threads.latest_ms`); `Tasks.jsx`; `test_api.py::test_thread_side_panel_tasks`.
- **Tasks: Move to Handled when done (R154):** a task on a conversation has a *Move to Handled when done* box (Tasks screen, conversation side panel). Tick it, and marking the task Done (Tasks, side panel or Home) moves the conversation's Inbox mail to 0. Handled, through the normal preview → confirm → guard path in the background (Done message with Undo; a problem opens the action window). Needs *Allow live Gmail changes*. `tasks.move_handled` (migration 032), `taskDone.js`; `test_task_move_handled.py`.

- **Review: Select for Handled for done tasks (R153):** a bar above the cards counts the conversations whose task is Done (none open); *Select for Handled* sets them to *Move to 0. Handled* and ticks them, ready for Review actions and approval. Nothing changes in Gmail before that (`pickDone` in `Review.jsx`).

- **Task counts:** each filter on the Tasks screen shows how many tasks it holds (Open 12, Due today 2, Overdue 3, Waiting on others 4, Done 30). Counted in the browser from the same list, same rules as the filter (`Tasks.jsx`).

- **Attachments under each email (R152):** the conversation lists the files attached to every email (📎 N on a folded one). A click reads the file from Gmail and opens it in a new tab (PDF, pictures, plain text) or downloads it (anything else, so an HTML / SVG file never runs as the app; `nosniff`, `no-store`). Nothing is stored but the list: saved at scan time in `messages.attachments` (migration 031); email scanned earlier reads its list from Gmail once, when it comes on screen. Pictures placed inside the email are not listed, as in Gmail. `attachments.py`, `GET /api/messages/{id}/attachments` and `…/attachments/{part}`, `Attachments.jsx`, `test_attachments.py`.

- **Links in the conversation summary open:** every web address in the summary (Status, For you, Key facts, Timeline, earlier emails…) is a link that opens in a new tab. Display only, so summaries already saved get links too; nothing is re-read or sent to Claude again (`Linked.jsx`, used by `Brief.jsx`).
- **Scan feedback at the top right:** *Scan now* and *Scan earlier mail* open a panel at the top right right away: what it is doing, a progress bar (or a moving bar while the total is unknown), new / failed counts, and when Google slows it down. When it ends: *Scan done* + what changed (or *Scan stopped* + the error), gone after 10 s or on ✕. Automatic 15-minute updates keep only the small top-bar line (`SyncBar` in `App.jsx`, `.scanpanel` in `styles.css`).

- **Review card: no tag twice:** a kind of work with the same name as a topic on the card (e.g. *Kids School*) showed as two identical tags. The kind-of-work tag is now left out when a topic of that name is shown (`WorkTypeTag` in `Review.jsx`).
- **Send no longer waits behind the scan:** Send took over a minute to open because the user's clicks shared the scan's Gmail connection and its "too fast" pauses (30 s up to 15 min). Clicks (Send preview / approve, action preview / execute, Undo, Formatted) now use their own connection, `S.quick` (`LiveGmail(quick=True)`, via `_click()` in `main.py`): no pacing, one short retry, then `GmailBusy` → 503 *Gmail is busy right now… Try again in a minute.* The scan keeps its patient connection. While Send… reads Gmail, the button reads *Getting it ready…* (`asking` in `Reply.jsx`). `test_quick_gmail.py`.

- **Reply, Reply all and Forward keep the conversation (R151):** a reply ends with the email it answers quoted as Gmail does (*On … wrote:* and `> ` lines), with the earlier emails nested under it when that email had none; a forward adds the earlier emails when the forwarded one has none. Gmail drafts too, and a draft edited in Review keeps the quote. The send preview scrolls.

- **Claude models per feature (D81):** Settings → *Claude models*. Summaries, My assistant, company types and drafts now use Sonnet 5.5 (half the price); briefs stay on Opus. *All back to Opus* reverts. My assistant no longer caches its prompt (it cost more than it saved). `models.py`, `/api/settings/models`, `test_models.py`.

## 0.1.45 — 2026-12-03 — Review leaves out mail already moved

- **Review leaves out mail already moved to Trash / Handled** (R148): `review.eligible` also skips Trash and Spam;
  opening Review starts a quick update from Gmail (`POST /api/sync {quiet}`, trigger `review`, skipped if one ran < 2 min
  ago) and after every update Review drops the cards that are gone (`om-synced`), without adding new ones or losing ticks.
- Help: Claude usage *Period* lists **Today** (the range shipped in 0.1.43, R149).

## 0.1.44 — 2026-12-02 — Star types, as in Gmail

- **Star types, as in Gmail** (R147, D80): clicking a star (or the empty ☆) opens a menu of 11 star types and *Remove
  star*. The type goes to Gmail with STARRED (`star_type` on the `star` action, other types taken off); if Gmail
  refuses the type label, Gmail gets a plain star and the app keeps the type (migration 030 `star_choices`,
  `analysis.star_map`), noted in Activity. Undo puts the earlier type back. Picker in `Star.jsx` (`STAR_CHOICES`,
  `setStarType`), ☆ also on Topics conversations, `test_star_toggle.py`, smoke check, Help.
- The **Starred** tag is gone from Review / Insights / conversation / Topics labels: the star icon next to the subject
  shows it (`Labels` in `Insights.jsx`, Review card).
- Smoke test: the *Task ✓* checks follow the R141 label (*Task · Open*).

## 0.1.43 — 2026-12-02 — Star and unstar, Undo, rules from a card, topic icons, see who wrote

- **See who wrote** (R145): Review cards show *From: **name** <address>* (`Review.jsx`); every open email in a conversation
  has a *From* line with name and address (`Thread.jsx`); company History shows the newest email's sender per conversation
  (`last_from` on `/api/orgs/{id}`, *You* for your own; `Crm.jsx`). `test_api.py`, Help.
- **New mail no longer missed on an open screen:** an automatic update that started and ended between two status
  checks (30 s apart) never showed *New mail arrived · Show*, so Review kept the list from when it was opened. A newer
  update time now counts as a finished update (`SyncBar` in `App.jsx`).
- **Star / unstar, as in Gmail** (R144, D79): click a star to remove it; an empty ☆ on the conversation, Review and
  Insights cards, Search and Home's important emails stars it (the newest email, as Gmail). Changes at once, back if
  Gmail refuses. Runs through the approved-action path (`star` / `unstar` in `actions.py` → `guard.modify`, STARRED), so
  it needs Allow Gmail changes + ALLOW; shown in Activity with Undo. Migration 029 rebuilds `action_items` for the two new
  kinds (draft links kept). `Star.jsx` (`toggle`, `toggleStar`), `test_star_toggle.py`, smoke check, Help.
- **Topic icons** (R143): Add to topic → New topic (and Topics → New topic) has an **Icon** row: icons suggested from
  the name (the best one is pre-picked), *More icons…* with a search box, or *No icon*. Click the icon on the topic page to
  change it. The icon shows on topic labels on every list, the Topics list and the conversation's Topics. Migration 028.
  New topics from Add to topic start with **No category** (was Business opportunity).
  Existing topics: Topics has **Add suggested icons (N)** (the best icon for each name with none), and every topic on
  the list has its icon to click and change.
- **Undo an approved action** (R142, D78): the *Done* message after *Approve and run* has **Undo** (the whole batch), and
  every row in **Activity** has **Undo**. Puts back only what the action changed and only where it still stands: Inbox /
  *0. Handled* labels, out of Trash, a saved draft deleted (while still a draft), a Follow up task canceled. A sent email
  cannot be undone. Same permissions as the action (ALLOW switch / Allow drafts), through `guard.py` (`untrash`,
  `delete_draft`); migration 027 (`undone_at`, `undo_detail`); `actions.undo`, `POST /api/actions/undo`; `test_action_undo.py`.
- Review cards: topic labels (and the kind of work) moved to the **right side**, next to the action; **＋** after them
  opens *Add to topic* (existing or new topic), and the labels update at once (`AddTopicButton` in `Review.jsx`).
- Review and Insights cards: the **task label** shows its status (*Task · Open* / *Task ✓ Done*); click it to toggle
  Open ↔ Done. The click does not expand the card (`TaskTag.jsx`) (R141).
- Review: **＋ Rule** on an open card (R140): From (this address / anyone @ domain / any sender) + Subject contains,
  taken from the email, → priority, suggested action, Assign to, Make a task. Saved as a plain rule in My assistant
  (`assistant.rule_from_card`, conditions `emails` + `subject`, `POST /api/assistant/rule`), run at once; the cards refresh.
  `RulePanel` in `Review.jsx`, `test_card_rule.py`, smoke check, Help.
- Search: **Order by** *Best match* / *Newest first*, kept per browser (`sort=date` on `/api/search`; Smart / By meaning
  put the best 60 matches in date order, Exact takes the newest with every word) (R139).
- Email text: the `*bold*` marks Gmail puts in the text part are shown as **bold**, without the stars (conversation + Review cards, `PlainText` in `EmailBody.jsx`).
- Claude usage: **Today** range next to 7 / 30 / 90 days / All time (chart, features and calls for today only).

## 0.1.42 — 2026-12-01 — Review remembers your pick, approve in the background, Already Replied, task details

- **Approve and run in the background** (R137, D76): the check box closes at once, the cards leave the list, ticks and open cards
  stay. A toast says Running / Done; a problem opens a window on any screen, with each row and why. Batches run one at a time,
  never retried; a failed draft keeps its text. `actionJobs.js`, `ActionJobs.jsx`, smoke checks, Help.

- **Review remembers the action you pick** (R136): changing a card's action (e.g. to Trash) is saved at once and survives a refresh,
  until it runs or a newer email arrives. Saved in the app only; Gmail still changes only after *Approve and run*. A failed save is
  shown. `review_choices` (026), `/api/review/choice`, `test_review_choice.py`, smoke check, Help.

- **Task details** (R135): **Details** (or a click on the title) opens a task: name, Assign to (team names suggested), next step,
  waiting on, note, when and where it was made, links to the email and company. The closed card shows *Assigned to*. A failed
  save is shown. `TaskDetails.jsx`, smoke checks, Help.

- **Task notes** (R134): *+ Add note* / *Edit note* on every task, in Tasks and in the conversation side panel. Saved in the app
  only (`tasks.notes`, already in 001). `TaskNote.jsx`, test, smoke check, Help.

- **Already Replied** (R133, D75): a Review card you answered (Gmail app, phone or here) has a green *Already Replied* label and
  suggests Move to Handled, also when your reply asks something back, a sent draft was still linked, or a junk mark was set.
  Forwards don't count; newer mail still in the Inbox clears it. `review.my_reply`, `test_already_replied.py`, smoke, Help.

- **Topic labels on every email list** (R132): Review, Home, Insights, Tasks, Search, the person page and company History show a
  conversation's topics as colored labels, at once when a topic is added or removed (one map, `/api/thread-topics`,
  `TopicTags` in `TopicTag.jsx`, reloaded on `om-topics` from `lib.js`). Coming up keeps its own. Test, smoke checks, Help.

## 0.1.41 — 2026-11-30 — Forward an email, formatted email fixes

- **Formatted email, fixes to 0.1.40** (R131, D72): a forward made in Gmail in another language (e.g. Hebrew) was folded under
  *Earlier emails*; an email sized by the window height (`100vh`) grew without end; a plain-text Hebrew email reads right to left.
  Hint on the conversation, Help (Safety, limits); smoke checks for Review *Show email* and for Gmail not answering.

- **Forward an email** (R130, D74): **Forward** on every email of a conversation, in the reply box and on the Review card. Pick the
  email, To / Cc, an optional note; *Send…* shows the whole text and every attachment (untick = left out), *Send now* sends that
  once. Same permission, token and single send path as a reply. A file that can't be read or changed = not sent; over 18 MB =
  refused. `forwarding.py`, `sending.py`, `test_forward.py`, smoke checks, Help. Not tried live.

## 0.1.40 — 2026-11-30 — Send replies from the app, Move to Handled, email groups, formatted email

- **Formatted email** (R128, D72): *Text / Formatted* on a conversation and on *Show email* in Review. Formatted reads the email
  from Gmail on demand (nothing stored), cleans it to an allow-list and shows it in a frame without scripts: links, tables, embedded
  pictures. Web images only after *Show images*. `mailhtml.py`, `/api/messages/{id}/formatted`, `EmailBody.jsx`,
  `test_mailhtml.py`, smoke checks, Help.

- **Review: Order by** (R127): *Priority* (default, the order it always had), *Newest* or *Oldest*, by the date on the card. The
  last choice is remembered per browser (`om-review-sort`). `Review.jsx`, smoke checks, Help.

- **Review cards show their topics** (R126): the topics a conversation was added to (Add to topic, Handle → Topic) are colored
  labels under the card title, click to open. Before, a saved topic was visible only on the conversation. `handling.topics_for`,
  `TopicTag` in `Review.jsx`, `test_handling.py`, smoke check, Help.

- **Email groups** (R125): *Save as group* under To / Cc saves the list with a name (`email_groups` 025, `groups.py`,
  `/api/email-groups`). Type the name in To or Cc and pick it: its addresses are filled in, nobody twice. *Groups* = edit,
  add, delete. The app always sends to the addresses it shows, never to a group. `test_email_groups.py`, smoke checks, Help.

- **Reply: To can be changed** (R124): *Change To / Cc* shows the sender as a chip that can be removed or replaced. Send, draft and
  *Write with AI* use that list (`to` in `reply_payload`, `sending.prepare`, `drafts.write`); empty To is refused, and the Send
  box says when the sender is left out.

- **Add to topic: Create works in the background** (R123): the dialog closes at once; the topic is saved without Claude
  (`add_if_exists`, `use_ai: false`), then `/api/topics/brief` writes the brief by topic id, never undoing a rename, edit or
  delete made meanwhile. A failure stays as a message (also after a reload); click = the dialog as filled. `topicJobs.js`,
  `TopicJobs.jsx`, `test_topic_background.py`, smoke checks, Help.

- **Pearl scrollbar** (R122, D71): on a computer the page's scrollbar is a string that bends around a pearl, which shows the
  percent. Red knots = P1 on Review, Home, Tasks (open) and Insights: hover for the name, click to go there. Phones keep
  their own bar. Side menu, dialogs and lists: rounded lavender bar, shown only with the mouse (or keyboard focus) in the area.
  `pearl.js`, `pearl.css`, smoke checks; for other apps: `design/PEARL_SCROLLER.md`.

- **Own topic categories** (R121): *+ New category…* in every topic category list (Add to topic, New topic, topic page). The
  lists offer every category a topic uses; same name in other capitals picks the existing one. `CatSelect` in `Topics.jsx`.

- **Send: Move to Handled** (R120): tick box in the *Send this email?* box; the last choice is kept per browser (off the first time). After Gmail confirms the send, the
  Inbox emails of the conversation go to `0. Handled` through the usual preview / token / guard (`moveToHandled` in
  `Reply.jsx`). Only emails that were there when the box opened; a newer one stops the move. Review: the card leaves the list. A
  lost answer says *did not finish*; the two previews run one after the other (shared connection). D73, smoke checks, Help.

- **Reply from the Review card** (R119): **Reply** on an open card opens the same reply box as the conversation page: type it or
  *Write with AI* (instruction optional, *Undo AI text*), then *Send…* or *Save as Gmail draft*, each shown before anything
  happens. Text is kept when the card closes. On the conversation the box moved above the emails; *Add To / Cc* is folded.
  Shared `screens/Reply.jsx`; smoke checks, Help.

- **Send a reply from the app** (R116, D70; replaces "never send"): Settings → *Allow sending* once (`gmail.send`, own
  token, off by default); on a conversation *Send…* shows From, To, Cc, subject and the exact text, *Send now* sends that
  one email, once. `sending.py`, `outbox` (024), `/api/send/preview`, `/api/send/approve`, `test_sending.py`; listed in
  Activity. Help and Settings no longer say the app never sends. Not tried live.

## 0.1.39 — 2026-11-30 — Gmail stars in the places that were missing

- **Star icons** (0.1.18, R81) on Customers (`last_gid`), Activity (`gmail_thread_id`) and Insights split-topic cards (`ids`).
  0.1.18 said "everywhere"; these lists carried no conversation id. Still none: [1] source links, sent emails in Activity.
- **Failed load, fixed**: `loadStars` gave up until the next scan; it now tries again every 5 s (not when signed out).
- Tests: `test_stars_api_and_lists_carry_the_conversation`, `test_split_threads_cards_name_their_conversations`; smoke: Customers,
  Activity, the real `/api/stars`, retry after a failed load.
- Help → Insights → Gmail stars.

## 0.1.38 — 2026-11-30 — Home, easier Review and conversations, company logos kept

- **Company name, logo and website** (0.1.18, D56): Help says when a site is read and why a letter can show; smoke check
  (letter, name, domain, typed website kept, bad address refused).

- **Side menu: group titles stand out** (R115): bigger, bold, purple, with a line between groups.

- **My assistant: Trash instructions also read automatic mail** (R114, D69): an SMS-service advert was never seen by the
  assistant. Claude-read instructions that say Trash now see automatic Inbox mail and can only suggest Trash there.

- **Conversation: newest email first, fold** (R113): click a sender's line to fold that email; **Fold all** / **Unfold all**
  above. Back keeps what was folded (`Messages` in `Thread.jsx`).

- **Review: Keep latest only** (R112): one button for all shown conversations: the newest email stays in the Inbox, all older
  Inbox ones go to `0. Handled` (any sender, also before the window), through the usual check and approval. Cards show
  *N in Inbox* (`older_inbox`).

- **Review: mail from a machine is not a question to you** (R111, D68): a no-reply newsletter with an unsubscribe link is
  suggested Trash; other machine / list mail is Keep P3, never Draft reply P2. A Handled / Trash suggestion from My assistant
  clears the old P2 and *Reply to*. `classify.machine_mail`, `test_newsletter.py`. Suggestions only; the user still approves.

- **Review: edit the reply draft before approving** (R110): the draft in *Check before anything changes* is a text box.
  The edit goes with the approval (`bodies` in `/api/actions/execute`; only the text of a reply, only before the first run)
  and is kept after Back or an expired preview; a newer email or a changed instruction writes a new draft. An empty draft can't be approved.

- **Wider pages**: on a computer pages start next to the side menu and use the full width (no 1200px centred column); the
  right-hand column (People on a company page, conversation side panel) takes about a third of the page.

- **Cards in My assistant and Review summaries** (D52): Claude gets the cards of the people who wrote in each conversation
  and their companies. A card alone never triggers an assistant action; plain rules don't read cards; saved summaries
  change with the next email. Email text and names can't pose as a card (`cards.safe`).

- **Home: scorecards and charts on top, then the lists**: 8 scorecards, *Next 7 days*, *Mail per day*, open tasks by
  priority, how long important emails wait. `home.stats`, `/api/home/stats`, `HomeCharts.jsx`.

- **Company logos**: a saved logo is never read from the web again on its own (only *Get name and logo*, or a changed
  website), and the browser keeps it for a year. A logo that fails to load (server restarting) is asked for again instead of
  staying a letter. Sites that hang up on the first try (teclens.com, supiramedical.com) are asked once more.

- **Star types, fixed**: Gmail's `!` `?` `i` icons come as `RED_CIRCLE` / `PURPLE_CIRCLE` / `BLUE_CIRCLE` (not `RED_BANG`…),
  so they showed as plain *Starred*; `YELLOW_STAR` showed yellow, but Gmail draws it blue. No new scan needed.

- **Home, the first page** (`#/home`, migration 023): critical tasks, reminders and important emails, *Today* or *This week*
  (Sunday to Saturday). Tasks and emails can be moved between the two; *Show on Home* on Review cards and the conversation
  page. App state only. `home.py`, `Home.jsx`, `/api/home`, `test_home.py`. Also repaired corrupted dashes in `main.py`
  (one showed in Search results).

## 0.1.37 — 2026-11-29 — Suggested company types: your no stays

- **✕ survives Ask Claude, fixed**: `orgsort.ai_batch` cleared `dismissed`, so a rule suggestion turned down came back when
  Claude picked the same type. Known limit: one answer is kept per company, the latest ✕ (`org_suggestions`, one row).
- **Customers sometimes failed to load, fixed**: parallel requests shared one prepared statement on the app's one SQLite
  connection (`InterfaceError: bad parameter or other API misuse`). `db.connect` now uses `cached_statements=0`. Stress test
  before / after: Customers 73 / 0 errors in 240 calls; Review + Insights + Tasks 38 / 2 to 6 (rest open, see CLAUDE.md).
- **Help corrected**: Customer mail can still be junk (Spam, Trash, your own rules); Customer also makes people VIP (D67).
- Tests: `test_claude_does_not_bring_back_a_type_you_turned_down`; smoke: instruction → To check → ✕ stays after a reload.

## 0.1.36 — 2026-11-29 — Insights: Move to Handled corrected

- **Overlooked → Move to Handled** (0.1.16), fixed: only the Insights call sends `close`, which adds the newest email when it
  is incoming, not handled and not in Trash / Spam. Mixed archived / Inbox conversations now leave the list; an older email
  is no longer labelled when the newest is handled or mine; Review is back to Inbox mail only (D66).
- Help → Insights: Move to Handled, Remove, and why a card can show *0. Handled*. Corrects "None of this changes Gmail".
- Tests: `test_move_to_handled_targets`, `test_insights_move_to_handled_archived_thread`; smoke: Cancel / Approve and move.

## 0.1.35 — 2026-11-29 — topics keep their own names

- **Topic names, fixed** (D65, R107): `learn` found a topic by its slug and overwrote it, so *M A* renamed *M&A*, and all-Hebrew
  names shared the key `topic`. `topics.find_key` (by name) and `free_key` replace the slug lookup in learn, rename and
  `handling.py`.
- **Topics → Create** sends `create`: a used name → 409 (it replaced that topic's words). **Learn again** sends the topic
  `key`: 404 after a rename elsewhere, never a second topic.
- The open-box bug fixed earlier was real (reproduced in a copy). Since D57 `App.jsx` resets every screen as well.
- Tests: `test_topic_names.py` (its collision tests fail on the old code); smoke: an open Rename box never carries over.
- 0.1.32 was a duplicate of 0.1.31, released by mistake, and removed. The number stays unused.

## 0.1.34 — 2026-11-29 — Renaming company types: fixes

- **Rename a type…** shipped in 0.1.16; documenting it found three bugs, fixed in `Crm.jsx`:
  - An open *Types…* box kept the old name after a rename from a list; leaving the box renamed the type back.
  - On a phone the *Rename* / *New type* box could open behind the bottom menu (now in the page flow, scrolled into view).
  - A refused or empty name stayed in the *Types…* box; it now goes back to the saved one.
- Tests: `test_rename_keeps_companies_and_rejects_taken_name` (0.1.16); six rename checks in `smoke.mjs`, phone and desktop.
- Known, not fixed: requests share one SQLite connection; two at once can fail with `InterfaceError` / `IndexError` (HTTP 500,
  seen on `/api/orgs`). See Open work in CLAUDE.md.

## 0.1.33 — 2026-11-29 — Topics: people actions fixed and explained

- **Move** checks the target topic before anything is changed (`topic_person`); it hid the person first.
- **No words on a topic name already in use** keeps that topic's words (`learn_topic`); *Remove word matches* (PUT) clears them.
- **Take out** message corrected: shared conversations go too. An emptied topic marks its last brief. Facts: long names wrap.
- Help → Topics: *People involved → Change* (0.1.16, was missing). Correction to the 0.1.15 entry: hiding a person removes
  them from the people list the AI wizard gets; their emails are still sent to it.
- Known: Facts and *Take out* cover a topic's newest 60 emails, so older conversations can appear after a take-out.
- Tests: `test_topic_move_to_missing_topic_changes_nothing`, `test_new_topic_with_a_taken_name_keeps_its_words`; smoke: hide, Show.

## 0.1.31 — 2026-11-29 — Tasks on a conversation: clearing the due date

- **Clearing a due date** (conversation side panel, Tasks) stores no date: `patch_task` saved `''`, which sorts before real
  dates. No saved task had one.
- Tests for the side panel Tasks card (0.1.17), which had none: `test_thread_side_panel_tasks`; smoke: add, same name
  refused, due date set and cleared, *Other open tasks*, tick done. HELP: one section instead of two paragraphs.

## 0.1.30 — 2026-11-29 — Coming up: Find again brings dates back

- **Coming up, fixed**: a date dropped by a full re-read (finder change or *Find again*) never came back, even when found
  again. *Find again* now restores it; moved and dismissed dates stay hidden. A full re-read goes oldest email first.
  Correction to the 0.1.15 cleanup: it dropped 263 dates on the real mailbox (36 of them upcoming), not 72. Measured on
  an in-memory copy, *Find again* restores 27, all past. Test: `test_find_again_brings_back_...`.

## 0.1.29 — 2026-11-29 — New topic keeps an existing topic

- **Add to topic → New topic, fixed** (R77, shipped in 0.1.18): the name of an existing topic replaced that topic's words
  with the (usually empty) words field, and its category with the default. `AddToTopic` now adds to the topic instead.
- Help → Topics: the Topics card on a conversation; it lists topics added by hand, not word matches.
- Tests: `test_thread_topics.py`; smoke: *New topic with an existing name keeps that topic*.

## 0.1.28 — 2026-11-29 — Reply: Add To / Add Cc fixes

- **Add To / Add Cc, fixed** (D64, R100; shipped in 0.1.15 as R68). Each reproduced by a failing test first:
  - Fast Enter took a person from the previous search (wrong recipient). `RecipientInput` picks only from results of the
    text as typed, and waits for the search. Drafts saved with these boxes since 0.1.15 may be affected.
  - A bare `@` did not list people. People already on the reply no longer use up the 8 suggestions.
  - Text that is no address was erased; it stays with *Not added…*.
  - Reply all: a person added to To was also in Cc. To now wins, ignoring upper / lower case.
  - Over 50 added people were dropped silently; now refused (400).
- Corrections to R68: "never repeated between To and Cc" was true only without Reply all; it had no browser check.
- Tests: 2 in `test_drafts.py`, 6 checks on phone and desktop in `smoke.mjs`.

## 0.1.27 — 2026-11-29 — Help and a check for "how long ago" on Review cards

- **Help → Review**: *6 days ago* (0.1.16, `fmtAgo`) is the newest incoming email still in the Inbox and not Handled, in
  calendar days, Eastern Time. The 0.1.16 entry said "last message", which was wrong.
- Smoke test: every Review card shows how long ago, phone and desktop (R98).

## 0.1.26 — 2026-11-29 — receipts: failed payments and unpaid bills stay in the Inbox

- **Receipt → Move to Handled, corrected** (D63, R97; the rule shipped in 0.1.15). It looked for *due* only in the words
  next to the amount, so a bill with its due date further down, or a payment that failed, was suggested Handled.
  `review.still_to_pay` reads subject and body; *Balance due: $0.00* still counts as paid.
- It also replaced the suggestion of **My assistant** and the *Keep* of a **delivery / trip**. Both now stay.
- The reason line names the keep rule in plain words (it showed literal asterisks). Tests in `test_charges.py`.
- Home (unreleased) uses the same check. See CLAUDE.md *Open work* 2h for an intermittent test failure.

## 0.1.25 — 2026-11-29 — LinkedIn profile fixes

- **LinkedIn profiles, fixes** (D62, shipped in 0.1.15):
  - Privacy: *Write profile* sent the last lines of the person's latest email to Claude (up to 600 characters). Now no
    email text: counts, dates and recent subjects only; Claude is told not to search for subjects.
  - A link found in mail is taken only when it has part of the person's name; links taken without one are cleared at the
    next scan (typed links stay).
  - Merging two people deleted the merged person's profile; it now moves over.
  - Profile text was broken at every web citation; *let me search* text is dropped; an unfinished answer is not saved.
  - The "$0.15 each" was a guess. The cost now comes from profiles really written (`profiles.avg_cost`); the batch is off
    until there is one, and stops when you leave the page.
  - Tests in `test_profiles.py`; first browser checks in `smoke.mjs`.

## 0.1.24 — 2026-11-29 — My assistant: fixes

- **Plain rules, fixed**: an instruction forced to *Plain rules* that the parser could not read ran with no condition, so on
  every email (7 of 7 in the demo). Now it does nothing and the screen says so (`unread`).
- **Undo, fixed**: undoing a priority / owner deleted the handling even if the user had changed it since.
- **Review suggestions, fixed**: a suggestion stayed on the card after newer mail arrived. It now ends (`_OUTDATED`).
- **Help → My assistant, corrected**: 14 / 3 days, 30 conversations a run, cap checked before each call and reset at
  midnight UTC, Undo per instruction. D61, R94; 3 tests in `test_assistant.py`.

## 0.1.23 — 2026-11-29 — charges stay within 60 days

- **Charges, fixed**: the 60-day limit applied only to the first pass, so *Scan earlier mail* added older charges (331 on
  the real mailbox, kept). `charges.find` is always limited. Test `test_mail_added_by_scan_earlier_stays_within_60_days`.

## 0.1.22 — 2026-11-29 — Claude usage: evening calls on the right day

- **Cost per day, fixed**: calls are stored in UTC but the chart ended on the local day, so calls after 19:00 ET were missing
  until midnight and `test_ai_usage` failed. Days are now local days (`ai_usage.DAY`, D60). My assistant's daily cap still
  resets at midnight UTC.
- *My assistant* has its own chart color; *People profiles* and *Conversation briefs* stay grey (8 distinct colors).
- **Audit**: all 10 Claude call sites call `ai_usage.record` (read in code). Known gaps, not fixed: (1) `messages.parse` can
  raise on a cut-off answer before `record` runs (7 sites); (2) `record` reads top-level `usage`, which leaves out
  declined attempts listed in `usage.iterations`. Help says so.
- Test: `test_days_are_local_days`.

## 0.1.21 — 2026-11-29 — New company types: choose what they work like

- **+ New type…** no longer starts on *Partner*: *Works like* must be chosen. The default made types such as *Business
  Expense* protect their mail from junk. Existing types are not changed (Customers → **Types…**). `Crm.jsx`, smoke test (D59).

## 0.1.20 — 2026-11-29 — Help: less left margin, Safety page corrected

- **Help starts next to the side menu** on wide screens (`.content:has(.helpwrap)`); smaller gaps, text up to 820px (was 720).
- **Help → Safety, fixed**: it said the Gmail changes permission "cannot send or write drafts". `gmail.modify` can; the
  guarantee is no send code (`test_safety.py`). *Activity*: the last 300 approved actions, not every change.
- Tests: `test_help.py` (unique pages, links resolve, the wrong claim stays out); smoke: Help menu next to the side menu.

## 0.1.19 — 2026-11-29 — Insights: VIPs first on every list

- **Insights order, fixed**: `waiting_on_them` and `long_threads` had no `vip`, so *Priority* skipped VIPs there although
  Help (0.1.14) said otherwise. Waiting: any To recipient is VIP; Long: a VIP wrote in it. VIP tag on those cards.
- The *Removed* lists follow **Order by**; the Overlooked hint no longer says "worst first".
- Test `test_insights_waiting_and_long_know_the_vip`; smoke: the three orders, remembered after a reload.

## 0.1.18 — 2026-11-29 — back and breadcrumb, amounts on Coming up, company logos

- **Amount and card on Coming up cards**: the same 💳 label as on Review cards (`ChargeTag.jsx`, `charges.for_reminders`).
  More money found: "current balance of $190.00 is due", "we will charge you", a scheduled card payment, and receipts from
  automatic senders in a conversation you forwarded or answered. The last 60 days are read again once (`charges.RULES`). A bill that "is due" is never suggested as Handled for its amount. D58;
  tests in `test_charges.py` and `smoke.mjs`.

- **Gmail star icons everywhere a conversation is listed**: Coming up, Tasks, Search, conversation page, company and person
  pages, My assistant, conversation summary, taught list, Insights *Where you chased*, the Review check window (Review
  cards, Insights cards and Topics had them). One map: `/api/stars` (`analysis.star_map`) and `Star.jsx`, loaded again
  after every scan. Test in `test_star_types.py`.

- **Back and breadcrumb on every screen** (D57): a bar under the top bar. *Back* is always the previous screen (was: *All
  customers*, *All people*, *All topics*, *Taught the AI*), as you left it: tab, filters, ticked and open cards, typed reply,
  scroll. The breadcrumb is the path taken; click a step to return to it. A deleted or renamed topic is skipped by Back.
  `nav.jsx`.

- **Topic labels on Coming up cards**: one colored label per topic of the conversation (color by topic id, click opens it) and
  *Add to topic* on the card. `reminders.listing` returns `topics`; `TopicTag.jsx`.

- **Topics on the conversation page**: *Add to topic* stays on the email and the dialog stays open, so a conversation can go
  into several topics (*Added ✓*). New **Topics** card in the side panel: open, take out, add. `ThreadTopics` in `Thread.jsx`.

- **Customers show the company name, logo and website** (D56, migration 022) next to the email domain. Read from each
  company's own website, in the background, when Customers opens; only companies with a type (Unsorted / Newsletter: the
  button on the company page). Name and website can be typed on the company page and then win. `orgsite.py`,
  `test_org_sites.py`.

## 0.1.17 — 2026-11-29 — tasks next to the conversation, Task ✓ on Insights

- **Tasks at the top of the conversation side panel**: the conversation's tasks (tick done, status, due date, add one) and
  the company's other open tasks. Replaces the read-only *Linked tasks* at the bottom. `ThreadTasks` in `Thread.jsx`.

- **Insights cards show their task**: after *Make a task* the card has a *Task ✓* tag and *Open task ✓*, kept after a refresh.

- **@ to add a person** (shipped in 0.1.14): Help page section (*Insights → Add a person with @*) and browser checks (list, Esc,
  Enter) in `smoke.mjs`. It inserts `@Name <email>`; the 0.1.14 entry left out the leading `@`.

## 0.1.16 — 2026-11-29 — Scan earlier mail, conversation summary, cards for people and companies

- **Scan earlier mail** (D55): the People dashboard shades months before the scan start (*Not scanned*) and can read 3 / 6 /
  12 / 24 more months, read-only. `refresh.scan_earlier` (window `after:… before:…`, skips saved conversations, does not
  move the history cursor), start date in `settings.scan_from`, `POST /api/sync {"from"}`, `/api/sync` and
  `/api/people/stats` return `scanned_from`. Runs on the server; asked for during an update, it is queued
  (`queued_from`, in memory: lost if the backend restarts). Progress in the box under the chart and in the top bar.
- Fix: the start date moves back only when every conversation was read. Before, one failed conversation moved it anyway and
  was never retried.
- Tests: `test_scan_earlier_*` (`test_people_stats.py`, `test_sync_job.py`); smoke: shading + queued state (responses faked).

- **Conversation summary** (D54, migration 021): opening a Review card or a conversation shows its status, what you need to
  do, who it waits on, summary, open items, key facts and timeline, including the emails quoted or forwarded inside it
  (they used to be cut when saved). Only emails not covered yet go to Claude; a forward of a conversation already
  summarised reuses that summary. Card one-liners are no longer rewritten for a label change. `brief.py`,
  `Brief.jsx`, `test_brief.py`.

- **Rename a company type from any Type list** (*Rename a type…*, your own types). A name already taken is refused
  (`crm.update_org_type`). Fix: marking with a brand-new type said "marked as Custom type".

- **Review cards show how long ago** the last message came: *Nov 23, 3:32 PM · 6 days ago* (`fmtAgo` in `lib.js`).

- **Cards for people and companies** (D52, migration 020): every person and company has *About* and *How to work with
  them*. Edit them on the person page, the company page, or right in a conversation (side panel *Cards*, *Company
  card*). **Write the draft** now follows the cards of everyone the reply goes to (incl. Add To / Cc) and their
  companies. The old person note *How to deal with them* moved to *How to work with them*. `cards.py`, `test_cards.py`.

- Insights → Overlooked: **Move to Handled** on each card (same preview → approve → Guard flow as Review). An archived,
  never-handled thread gets the label on its newest incoming message (`actions._targets`).

## 0.1.15 — 2026-11-29 — My assistant, Add To / Cc, own company types, suggested types, star types, LinkedIn profiles

### Fix: topic page saved onto the wrong topic
- The topic page now resets when you move to another topic (Back button, a link). An open Rename / Change words /
  Edit box could carry over, and while the next topic loaded the old one was shown — Save then changed the wrong topic.

### Release script: commit + push with nothing to type
- `deploy.bat` now releases to GitHub like traceability-matrix: version check → all tests → commit everything with the
  message taken from `release_notes.json` → push when ahead of `origin` (commit and push checked separately). Fly.io is
  skipped unless `--fly`; `--no-tests` skips tests. No typed DEPLOY confirmation any more. `.gitignore`: `frontend/e2e/*.log`.

### Topics: people one by one
- Topic → People involved → **Change** on each person: set their category (customer, supplier, …; Auto = from the
  company), **Hide from this topic** (listed apart, *Show* brings them back; conversations stay), **Take out their
  conversations (N)**, or **Move (N)** those conversations to another topic. The name opens the person page.
  `POST /api/topics/{key}/people` (`hide` / `show` / `take_out` / `move`), migration 019 `topic_people_hidden`;
  hidden people are left out of the AI wizard's people list (their emails are still sent). Test `test_topic_people_hide_take_out_and_move`.

### Topics: no words = nothing connected
- A new topic with an empty *What to look for* no longer uses its name as the search words (a "Deel Expenses" topic
  matched every email with "expenses"). It starts empty; add words or conversations later (`main.learn_topic`,
  `topics.learn`). Topic page: **Remove word matches** (clears the words, keeps hand-added conversations) and a
  **Delete topic** button at the top. Test `test_topic_without_words_connects_nothing`.

### Add people to a reply (R68)
- Thread → Reply as a draft: **Add To** / **Add Cc** fields with autocomplete from People (name, email or `@`);
  a full typed address is accepted. `actions.preview` takes `extra_to` / `extra_cc` (plain addresses only, de-duplicated,
  never repeated between To and Cc; anything else → 400). Reply all now lists the actual Cc addresses.
  `RecipientInput` in `Mention.jsx`; also styles for the `@` dropdown (`.mention`), which had none.

### My assistant (D51, R67)
- `assistant.py` + migration 017 (`assistant_instructions`, `assistant_actions`, `assistant_ai_seen`, `assistant_runs`).
  Standing instructions in plain words, followed after every scan, on add / change and on **Run now**.
- Plain parser → plan {when, do}: company type / company / domain / VIP / colleague / bulk / words / asks something /
  no answer for N days → task, priority + owner, VIP the sender, company type (unsorted only), or a Review step
  (Handled / Trash / Keep / Draft reply). Clear plans run free over the last 14 days.
- Unclear instructions → Claude (`claude-opus-5-5`, effort low, no tools, mail as data, structured output, only the
  instruction + conversation asked about), last 3 days, each revision once, while today's assistant spend is under the
  daily cap (`assistant_cap_usd`, default $1; recorded in `ai_usage` as *My assistant*).
- Acts alone on app state, never over the user's own choices; every action logged with **Undo** (never redone). Gmail
  steps are only suggested: the Review card shows *Your assistant: “…”* and the user approves the batch as usual.
  VIP marks by the assistant are `vip_set='assistant'` (VIP rules leave them).
- Ideas: starters + learned from your own P1s and tasks per company; *No* is remembered.
- API: `GET /api/assistant`, `PUT /api/assistant/settings`, `POST /api/assistant/understand`,
  `POST/PATCH/DELETE /api/assistant/instructions`, `POST /api/assistant/run`, `POST /api/assistant/actions/{id}/undo`,
  `POST /api/assistant/ideas/dismiss`. Screen `Assistant.jsx` (`#/assistant`, menu *My assistant*).
- Tests: `test_assistant.py` (8, Claude stubbed), smoke step (instruction read as a rule, suggestion in Review, Undo).

- Companies: **add your own types** (Distributor, Reseller…) from any Type list → *+ New type…*. Each one *works like* a
  built-in type, so junk, VIP and priority rules still apply. Customers page → **Types…** to rename, change or delete
  them (a deleted type's companies keep the built-in type). Migration 018 `org_types`, `organizations.type_id`;
  `/api/org-types`; tests `test_org_types.py`.

- Review: a **receipt or refund** (💳 found) is suggested **Move to Handled** instead of *Draft reply* — you still
  click. Not for a bill with an amount due, a VIP, a customer / prospect / lead / partner, a conversation with a task
  or your handling, or a sender with a Playbook rule (a *keep* rule keeps them in the Inbox).
- Starred mail shows **which star**: Gmail's star types (Yellow star, Red bang, Green check, Purple question… —
  label ids `YELLOW_STAR`, `RED_BANG`, …, already in the scan) replace the plain *Starred* label on Thread, Insights
  and Topics, with Gmail's icon and colour, and Review cards get a star tag (the newest starred message's type).
  `analysis.STAR_TYPES` / `star_types()`, `StarTag` in `Insights.jsx`, `tests/test_star_types.py`.
- People: **LinkedIn** link per person (typed, or found in their email signature; *Find on LinkedIn* search link; `in`
  badge in the People list) and **Write profile** — Claude + web search + what our mail shows → who they are,
  background, company, talking points, cited. **People → Profiles** runs it for VIPs / leads (skips < 90 days, cost
  shown first, Stop). Migration 016, `profiles.py`, ai_usage source `profile`. The app never scrapes LinkedIn.
- Coming up cards say what they are: the conversation's summary, who wrote the email and to whom (names open the
  person), when, how many emails, and the words the date was found in. **Open email** / **Open in Gmail** on every card;
  *Remind me* → **Make it a task**, *Dismiss* → **Not a reminder**, the rest under **More…**.
- Date finder: "Sep 28 – 4 hours" is no longer a range to Sep 4 next year; "Nov 30 – 3" ends Dec 3. When the finder
  changes (`FINDER_VERSION`), the next look reads all kept mail again and drops the dates it no longer finds (not ones
  that became tasks) — this clears the "Sep 1 – Mar 31" style cards left by the first version (72 on the real mailbox).

### Suggested company types (`orgsort.py`, migration 012 `org_suggestions`, Customers → To check)
  - **Ask Claude runs in the background** (`orgsort.AiJob`, own thread + own connection in live): batch after batch
    until every unsorted company has a suggestion, and it keeps going when you leave the page. Progress in
    `GET /api/orgs-sort` → `ai` {running, done, total, error}; the page polls every 3 s while it runs.
  - **Accept all N** on the Customers banner (`POST /api/orgs-sort/accept-all`, asks first): every suggested type
    is set at once. Tests: `test_ai_job_runs_every_batch_in_the_background`, `test_accept_all_suggestions`.
  - **Better rules + your instructions** (Customers → *How it decides…*): only mail from people at the company (and
    mine) counts — a colleague's or a bot's message in the same thread no longer makes fireflies.ai a customer;
    automatic senders (`AUTO_SENDER`: noreply, notifications, bots like fred@) → *Supplier* / *Newsletter*; customer /
    prospect needs a medical / life-science sign (domain name or *their* words: FDA, 13485, MDR…) or much more
    evidence; investor domains never become *partner*. Instructions in `settings.orgsort_instructions` (default names
    our medtech customers and common tools): "domain is a type" lines apply at once (source `you`, *Your rule* tag),
    the whole text goes to Claude in `<my_instructions>`. The Claude prompt now decides what the company *is* first,
    and each line says who wrote it (them / auto / me). **Ask Claude again** (`{again: true}`) drops Claude's
    suggestions for unsorted companies (✕ answers stay). API `GET/PUT /api/orgs-sort/instructions`. Tests in
    `test_orgsort.py` (bot = supplier, medtech needed, domain lines win).

## 0.1.14 — 2026-11-29 — charges on Review cards, VIP rules, Claude usage, Insights order, Help pages

### @ to add a person
- Insights comments and the Teach box: type `@` and a few letters → pick a person from People (name or email,
  ↑↓ Enter / Tab, Esc). Inserts `Name <email>`. Local search, no AI call (`frontend/src/Mention.jsx`).

### Help in pages
- Help is split into pages with its own menu (Start here, then Getting started · Daily work · Customers and people ·
  Teach the app · The app), Back / Next at the bottom, a dropdown instead of the menu on the phone. Route
  `#/help/<page>`. `Help.jsx` (moved out of `Settings.jsx`) splits `user-manual/HELP.md`: first `#` = Start here, each
  later `#` = a menu group, each `##` = a page. HELP.md reorganised; Review split into Review + Priority and kinds of
  work, Playbook into Playbook + Teach the AI and knowledge pages + How I reply.
- `md()` (lib.js): wrapped lines join into one paragraph (they showed as separate paragraphs), an indented line continues
  a list item, in-app links `[text](#/help/safety)`.
- Looks: menu in its own panel with a line icon per group, the page as a document (breadcrumb *Help › group*, large
  title, 15px text, numbered steps in circles, tables with a header row), Start here group boxes, Previous / Next cards.
  *Show all hints again* moved to Start here.
- Smoke test: Start here + the Review page.

### Insights: order by priority or date
- Overlooked, Waiting on them and Long or split: **Order by Priority · Newest · Oldest** (remembered, `om-insights-sort`).
  Priority = the user's P1/P2/P3 from Review → Handle, then VIP, then score / days waiting / messages. Cards show the
  `Prio` badge; long threads show their last date.
- `/api/insights` adds `priority` (from `thread_handling`, not cached) to every list item; long threads get `last_ms`.
- Test: `test_insights_carry_priority_and_dates_for_ordering`.

### Rename a topic
- Topic page: **Rename** next to the name (Enter saves, Esc cancels). `PUT /api/topics/{key}` takes `title`; the key
  follows the new name (Learn again finds topics by name), linked kinds of work move with it; a name already used → 409.

### Charges on Review cards (D50, R65)
- `charges.py` + migration 015 (`charges`): plain text finder for receipts / orders / bills — amount + currency
  ($ € £ ₪, USD/EUR/GBP/ILS/NIS), card last 4 + brand (*Bank* for a bank account), charge or refund. Order total /
  amount charged / due beats line items; context stops at the neighbouring amount; savings, discounts, `-$0.21` credits,
  `$21K` deal talk and meeting recaps skipped. Person-written mail (thread I answered, or my own domain) needs a card.
- Runs after every scan (`syncjob`) and on Review load; cursor `charges_cursor`; first pass = last 60 days.
- Review card chip `ChargeTag` (💳 $4.99 · …4400, tooltip = the words around it); `review.run_review` adds `charge`.
- Tests: `test_charges.py` (7). Dry run on the real DB: 60 charges in 2,282 emails of the last 60 days, 18 with a card.

### Claude usage and cost — side menu tile + Claude usage screen (D49, R64)
- `ai_usage.py` + migration 014 (`ai_usage`): one row per Claude call — feature, model, tokens (input / output / cache read /
  cache write), web searches, cost fixed at write time from the price map (Opus 5.5 $4 / $20 per 1M tokens, ...). Recorded in
  `summaries`, `topics.ask_claude`, `wizard.run` (each paused-turn round), `drafts.write`, `knowledge.ask_claude`,
  `reply_style.learn`, `orgsort.ai_batch`. Never raises, no email text.
- Credit: typed by the user (`POST /api/usage/credit`), counts down from the calls after it.
- API: `GET /api/usage/tile`, `GET /api/usage?days=&source=`.
- UI: side menu tile (all time, this month, today, credit left) → `#/usage` (`Usage.jsx`): KPIs, credit bar, cost per day
  stacked by feature, features bars + grid, by model, input / output / cache / web split, prices, sortable calls + CSV.
  Nav item *Claude usage* under Learning. `HBars` takes a `fmt`.
- Tests: `test_ai_usage.py` (6).

### Automatic VIP — Playbook → VIP rules (D48, R63)
- `vip.py` + migration 013 (`vip_rules`; `people.vip_set`, `people.vip_reason`; earlier hand marks kept as `vip_set='user'`).
  Rules: one company, email domain, role words, company type, outside people I wrote to N+ times. Seeded once:
  *everyone at customer companies*. First match = the reason. Hand marks win; `importance: "auto"` on `PATCH /api/people/{id}`
  hands a person back to the rules.
- Applied at boot, on VIP rule / company-type change (`patch_org`, `orgs-sort/bulk`) and at the start of every rules pass
  (`sync.apply_rules`, so after every update). A change re-runs the sender-rules pass (VIP mail is kept).
- App suggestions (existing company types, companies with the most two-way mail, people you write to often) with who they
  add; *No* is remembered. *Say it in your words* → proposed rules by plain matching (no AI).
- API: `GET /api/vip`, `POST/PATCH/DELETE /api/vip/rules`, `POST /api/vip/suggestions/dismiss`, `POST /api/vip/understand`.
- UI: Playbook tab **VIP rules** (`VipRules.jsx`), person page *VIP by rule: …* / *Let the VIP rules decide*.
- Tests: `test_vip.py` (8), smoke step (seeded customer rule, rule in plain words).

## 0.1.13 — 2026-11-29 — release notes link + version management (D47)

- `Settings.jsx`: new screen `ReleaseNotesScreen` (`#/releases`, newest entry open, hint); opening it stores the version in
  `localStorage` `om-seen-version`. `isNewVersion()` drives the *New* mark.
- `App.jsx` `NavList`: the account block ends with *v{version} · Release notes* (side menu and phone drawer); route
  `releases` (highlights Settings). Settings → About: version + *Release notes* link (the inline list moved to the screen).
- CSS `.verlink`, `.newtag`.
- Version management: `tests/test_version.py` (main.py VERSION = package.json = newest release note = CLAUDE.md; notes
  newest-first and unique); `test_api.py` checks `/api/release-notes` matches `/api/status`. Rules in CLAUDE.md.
- Smoke: route `releases` shows *Release notes*.

## 0.1.12 — 2026-11-29 — reminders: Tasks → Coming up (D46, R59, R60)

- `reminders.py` + migration 011 (`reminders`, `reminder_skips`): plain date finder over kept mail (no AI). A date
  (`Dec 4 - Dec 8`, `December 4, 2026`, `4 Dec`, `2026-12-04`, `by Friday`, `tomorrow`) counts only when nearby words give
  it a kind (delivery / meeting / due / payment / renewal / travel) or a time is next to it. Skips: dates before the email,
  windows already started or longer than 21 days, quoted history, events and sales in newsletters (bulk mail keeps only
  delivery / payment / renewal / travel). A newer email in the same conversation replaces an older date of the same kind.
  "Signature needed." is noted on deliveries. Runs on new mail only (cursor `reminders_cursor`) after every scan (SyncJob),
  on the Review load and on Coming up; **Find again** re-reads all kept mail.
- API: `GET/POST /api/reminders`, `PATCH /api/reminders/{id}`, `POST /api/reminders/{id}/task` (Remind me → task due that
  day, one per reminder), `POST /api/reminders/{id}/skip` (*Don't find these from &lt;domain&gt;*), `POST /api/reminders/find-again`.
- Tasks screen: tabs **Tasks | Coming up** (`#/tasks/coming`, `ComingUp.jsx`): add a reminder by hand (title, date,
  optional until-date, time, note), grouped by day (Today / Tomorrow / date), views Coming up / Passed / Done, Remind me,
  Done, Change date, Dismiss.
- Review card: date chip (📦 Dec 4–Dec 8) and **Remind me** (pick a date). A delivery or trip suggested as *Draft reply*
  becomes *Keep in Inbox* ("Nothing to answer") — order confirmations are not questions.
- Dry run on the real mailbox (read-only, 5,277 kept emails): 32 upcoming dates, most real (bills, deliveries, meetings,
  hotel stay, renewals); remaining noise is promos and Google notices → Dismiss / Don't find these.
- Tests: `test_reminders.py` (7), smoke step Coming up (found meeting, manual window, Remind me).

## 0.1.11 — 2026-11-29 — status lights for Gmail and Claude (D45, R57)

- `GET /api/status` adds `claude_ready` (`ANTHROPIC_API_KEY` is set; no API call is made to check it).
- `App.jsx` `StatusLights` in the top bar, before the sync bar: **Gmail** green (connected; tooltip lists read · drafts ·
  changes allowed · never sends), amber (demo mailbox), red (not connected); **Claude** green (key set) / red (no key → plain
  summaries and templates). Click → Settings. Phone: dots only (`.lightname` hidden under 640 px). The side-menu account block
  shows the same two lines instead of the old *Gmail connected (read-only)* text. CSS `.lights`, `.dot.green|amber|red`.
- Tests: `test_status_says_fake_and_never_sends` checks `claude_ready` follows the key; smoke checks both lights.

## 0.1.10 — 2026-11-29 — search by meaning covers the whole mailbox (D33, R36)

- First full index of the real mailbox done by the running app: 8,542 of 8,542 messages. Measured on a copy:
  8,521 messages in ~18 min on the laptop CPU (≈8 per second), a run with nothing new 0.3 s, a query ≈25 ms.
- Checked on real mail: Hebrew ↔ English matches work (*price increase* → *בקשת הצעת מחיר*; *הצעת מחיר* → *Pricing Discussion*);
  relevant hits sit at cosine distance ~0.3–0.5, noise from ~0.54, so `SEMANTIC_MAX_DISTANCE` stays 0.55 (Smart) / 0.70 (By meaning).
- `semantic.LocalEmbedder`: a cut-off download (`INVALID_PROTOBUF` / corrupted files) deletes only that model's cache folder and
  loads once more; other errors still surface in Settings. `HF_HUB_DISABLE_SYMLINKS_WARNING` set (Windows without symlinks).
- Tests: `test_semantic.py` + self-heal and no-hiding cases (117 backend tests pass).
- Known: `frontend/e2e/smoke.mjs` stops at the desktop People step (*Kai Morgan* button not found after the phone pass edits him;
  `/api/people` still lists him), so the People screen and test need a look; the meaning-search smoke checks pass on phone and desktop.

## 0.1.9 — 2026-11-29 — Review follows your current rules (D42, R55)

- `review.recommend` checks `Rules.treatment` before the saved `threads.excluded` mark: *keep* / *important* clear it, *junk* (nobody replied) → Trash. This works right away, before a rules pass has run.
- `classify.classify_thread`: a *trash* sender rule counts as junk (`rule_junk`) like *junk*, so that mail leaves Insights, People and search.
- `PATCH /api/people/{id}` with `importance` starts the rules pass (a VIP counts as *important*). `POST /api/playbook/apply-rules` runs it on demand, or queues one more pass if a run is in progress (`SyncJob._rules_again`).
- The rules pass still runs without a Gmail connection: it changes saved mail only, and reads nothing again.
- Tests: `test_apply_rules.py` (5: keep brings junk back with its text, junk is local and reversible, replied threads never become junk, Review rule beats the saved mark, rules job runs without Gmail). `test_scan_now_endpoint` waits for the rules pass that a rule change starts. Smoke: Playbook shows *Apply rules to saved mail*.

## 0.1.8 — 2026-11-29 — tasks stay linked to their email; rules re-apply to saved mail; Select all on Review

- **Select all** (R53): a checkbox row above the Review cards ticks or unticks every card in `shown` (the current range + action filter). Rows ticked under another filter stay ticked. When only some cards are ticked, the box is indeterminate. The label says how many and which filter (`Select all 20 · Trash`). `Review.jsx` only, no API change.
- HELP: Review step 3 mentions Select all.
- Smoke test: Select all ticks every card and the bottom bar counts them; clicking it again clears them.

- **Review card keeps its task** (D43, R50):
  - `review.run_review` adds `task` (`id`, `status`, `title`) to each item: the conversation's task, with Open first, then Waiting, then the newest.
  - The card shows a **Task ✓** tag. The *Mark as task* link becomes **Open task ✓** (with the status when it isn't Open) and goes to `#/tasks/<id>`. The state survives a refresh.
  - `Tasks.jsx` reads the route param. That task is shown whatever the filter, highlighted (`.sel`) and scrolled into view.
  - `POST /api/tasks` returns the existing task's `id` when the `dedup_key` already exists (`created: false`). Before, it returned a meaningless `lastrowid`.
  - Test: `test_review_card_keeps_its_task_after_refresh`. Smoke: Mark as task → Task ✓ after a reload → Open task opens Tasks.
- **A task or handling stops a Trash suggestion** (D44, R52): when a conversation has a task or saved handling (priority / kind of work / owner / topic), `review.py` turns a *trash* suggestion into *keep*, and the reason says why. Test: `test_task_or_handling_turns_trash_into_keep`.
- **Rules re-apply to saved mail** (D42):
  - `sync.apply_rules` runs as SyncJob trigger `rules` after any sender-rule or VIP change, and also at the end of every update.
  - Kept → junk is local. Junk → kept re-reads only those threads (read-only).
  - In Playbook → Sender rules: *Apply rules to saved mail* + the last pass.
  - Tests: `test_apply_rules.py`.
- HELP: Review → *Mark as task*; Playbook → rules apply to saved mail.

## 0.1.7 — 2026-11-29 — knowledge pages are easy to reach; Review 30 / 90 days

- **Review: Last 30 days and Last 90 days** (R49): new ranges next to Today, Last 7 days and All Inbox. They use the same `start`/`end` query as 7 days (`Review.jsx` `RANGES` + `DAYS`) and are remembered like the others (D38).
- **The ALLOW switch is remembered** (D40), announced in the release notes now; it was released in 0.1.6.
- `run_tests.bat` polls `/api/health` for up to 60 s before the smoke test, instead of a fixed 5 s wait. The server now takes about 20 s to start. Two runs at once on port 8049 still kill each other's server, so use another port for a parallel run.

- **Knowledge pages** (D41, R36b, R48): the teach-from-sources design is now a recorded decision.
  - Trust order: notes, then files and web pages, then emails. Emails count only for *where it stands today*.
  - Sources and emails are data; the model gets no tools.
  - Invented citations are dropped.
  - Files are read-only, and URLs must be http(s).
- **Ways into the page:**
  - The Teach dialog's **Add sources (files, web) →** saves the notes so far (or creates an empty teaching) and opens `#/knowledge/<key>`.
  - The *What the app already knows* box links to an existing page (`page_version > 0`).
  - In Playbook → *Taught the AI*, each term opens its page and shows a *Knowledge page vN* tag.
- `teach.block` keeps only items whose notes or page have text (`knowledge.prompt_text`), so a term with only sources and no page adds nothing to prompts.
- DECISIONS: the second D39 (*ALLOW switch is remembered*) is renumbered **D40**; the reference in D37 and CLAUDE.md is updated.
- HELP:
  - How to reopen a knowledge page.
  - Review: Allow Gmail changes and junk cards (session 9b); Settings hint.
- Smoke test: add HELP.md as a source to the knowledge page, write the page (no AI), check the page has no sideways scroll.

## 0.1.6 — 2026-11-29 — Teach the AI explains what it is for

- **Teach the AI note** (D39, R46): `Teach.jsx` always shows a note under the text box (it can't be closed like a hint).
  - *About something*: put what a name or term means. The AI uses it in topic briefs and analyses that mention it.
  - *How I write*: put how you write. The AI uses it in every reply draft.
  - Both say it never moves, keeps or trashes mail, and point to **Playbook → Sender rules** (email or domain → keep / junk / important / handled / trash) for that.
  - Card summaries don't use what you teach (`summaries.py`), so the note doesn't claim they do.
- HELP: Teach AI now lists what to put, what it does and what it doesn't do, with the example *domain `fireflies.ai` → keep*.
- Smoke test: the Teach dialog shows the Sender rules note.

- **The ALLOW switch is remembered** (D40): *Allow live Gmail changes* is stored in `settings` (`live_writes`) and stays on through restarts (including `--reload`) until you turn it off or use *Turn off Gmail changes*. Every change still needs an approved batch and its confirm token. Test: `test_live_switch_is_remembered_until_turned_off`.

## 0.1.5 — 2026-11-29 — Review remembers your choices, Allow Gmail changes, junk card summaries

- **Review remembers the last range and filter** (D38): `Review.jsx` keeps the range (`today` / `7d` / `backlog`) and the action filter in `localStorage` (`om-review-range`, `om-review-filter`), per browser. A stored filter with no rows in the current range shows All (its pill is hidden) and comes back when that action has rows again. Smoke test: range survives a reload.
- **Allow Gmail changes** (D37): Settings → *Allow Gmail changes* asks Google for `gmail.modify` alone and stores it in its own `backend/secrets/token_modify.json`. It is never merged with the read or drafts tokens, and `auth.save_modify_token` refuses compose, send and full-mail scopes.
  - `LiveGmail(creds, draft_creds, modify_creds)`: `can_write` is true only with that token.
  - `_write_modify_messages` calls `users.messages.batchModify` (≤1000 ids per call). `_write_trash_message` calls `users.messages.trash`. There is no delete and no send code.
  - The guard rules are unchanged: an approved batch with its confirm token **and** the ALLOW switch, which is off after every restart.
  - *Turn off Gmail changes* (`DELETE /api/settings/changes`) deletes the token and switches ALLOW off.
  - The refusal now reads "Gmail changes are not allowed yet. Settings > Allow Gmail changes." instead of "Reconnect with write access".
  - Tests: `test_changes.py`.
- **Junk cards no longer say "message body is empty"**: junk threads keep no body, so `summaries.summarize` no longer sends threads with no stored text to the AI, and deletes AI summaries already made for them.
  - The plain card says why there is no summary, e.g. "Promotion. The text isn't kept for junk, so there is no summary."
  - Sync now also keeps the Gmail snippet (~200 characters) of a junk thread's latest message, so new junk cards have a line of real text.
  - Test in `test_summaries.py`.

## 0.1.4 — 2026-11-29 — drafts, How I reply, knowledge pages, people dashboard, handling, card summaries, search by meaning

- **Reply drafts** (D31, R34): `drafts.py`. The user's instruction, the tone page, the *How I write* lessons and the taught terms are trusted. The emails are data inside `<emails>`. No tools; the model returns text only.
  - `/api/drafts/write`. `draft_requests` (006) logs each instruction and the text the AI wrote.
  - Without a key, a template is used.
  - The draft is saved to Gmail through the approval flow (`actions.py` → `guard.py`).
  - Settings → **Allow drafts** (`gmail.compose`, own `token_compose.json`); **Turn off drafts** = `DELETE /api/settings/drafts`.
  - Review: *Draft reply* rows take an instruction each, and the AI writes them at **Review actions**.
  - A conversation with a reply draft gets the suggestion *Move to 0. Handled*.
  - Tests: `test_drafts.py`.
- **Teach on every message** (R35): *Teach* per message, *Teach from what I wrote* on your own mail, and *Teach the AI from this reply* after saving a draft.
  - `teachings.kind` = `term` | `writing` (006). *How I write* lessons go into every AI draft.
- **Teach from sources** (R36b): `knowledge.py` + 007 (`teaching_sources`, `teachings.page_*`, `teaching_page_revisions`).
  - A knowledge page per taught term, at `#/knowledge/<key>`.
  - Sources: a file, a folder (only the files that name the term), or a URL. HTML, MD, txt, docx, pptx and PDF (pypdf) are read.
  - Claude writes a structured, cited explainer. Trust order: notes > documents > emails; emails count only for *where it stands today*.
  - Old pages are kept as revisions. `teach.block` adds the notes and the page to every prompt that mentions the term.
  - Phrase match instead of loose word matches.
  - Endpoints: `/api/knowledge/*`. Tests: `test_knowledge.py`.
- **People** (R37): `crm.py` + 005.
  - Person category (customer … contractor, supplier, colleague, investor, advisor, personal), phone, relationship.
  - Add / split email addresses; merge duplicates. Company type, owner, since and domains.
  - Every edit bumps `crm_rev`. `PATCH /api/people/{id}`, `/emails`, `/merge`, `PATCH /api/orgs/{id}`.
- **People dashboard** (R37): `people_stats.py` + 005 (`stat_threads` / `stat_rows` / `stat_hours` / `stat_cache`).
  - Per-conversation counts are recounted only when the Gmail revision or the junk state changes.
  - The dashboard per period is cached; **Refresh** rebuilds it only when the signature (data rev | crm rev | day) changed.
  - Charts, Scorecards (score 0–100: recency 40, volume 30, two-way 30) and Reports. `/api/people/stats(.csv)`.
  - Routes `#/peoplestats` and `#/person/<id>` (`People.jsx`, `charts.jsx`). Tests: `test_people_stats.py`.
- **Handling on Review cards** (R38): `handling.py` + 010 (`work_types`, `thread_handling`).
  - Priority (⚑ P1 everywhere), kind of work, owners (→ task) and topic link.
  - *Remember for similar emails*: domain + words. The `[TAG]` in the subject is the default word.
  - The best match shows as *Looks like … Apply*.
  - `GET /api/handling/options`, `POST /api/handling`, `GET/PUT/DELETE /api/work-types/{id}`. Review `HandlePanel` /
    `Suggestion`; Playbook → **Kinds of work** (`WorkTypes.jsx`).
  - `Prio` badge in `App.jsx` (⚑ P1 with `.P1.hi`), used in Review, Tasks, Thread and Crm.
  - Fix: `Playbook.jsx` follows `?tab=` from the URL (`useEffect` on `qtab`), so `#/playbook` → `#/playbook?tab=x`
    switches tabs without a remount (the smoke check *playbook?tab=style shows Why you answer* failed before).
  - Tests: `test_handling.py` (match rules, save → task / topic / type, update not duplicate, API). Smoke: P1 flag;
    Handle → Kind of work + Assign to → Save → *Next email like this will suggest* + owner tag; `#/playbook?tab=types`.
- **Review card summaries**: `summaries.py` + 009 `thread_summaries`.
  - A topic plus a one-line gist (≤ 22 words).
  - Plain extractive version always: cleaned subject + first real sentence.
  - With a key, Review posts the plain-only cards (max 60) to `/api/review/summaries`, and Claude (`SUMMARY_MODEL`, default `claude-opus-5-5`) writes them. Cached per thread revision.
  - Emails are data; no tools. Tests: `test_summaries.py`.
- **Help: Waiting on them** explained in full: last message mine, request words, ≥ 3 days, not internal.
  Gap noted (R40, open): requests to colleagues are not tracked.
- Tests: 103 backend; `run_tests.bat` passes (backend, build, Playwright phone + desktop, 74 checks).
- **Claude API key** (AI briefs, AI wizard, drafts, Learn my style): read from the Windows `ANTHROPIC_API_KEY`
  environment variable (machine-wide, the same key traceability-matrix uses), so nothing is pasted anywhere.
  Optional per-app override: one line in `backend\secrets\anthropic_key.txt` (git-ignored), read by `run_dev.bat`.
  The wizard's "AI is off" message names that file. `run_tests.bat` still blanks the key, so tests never call Claude.
- **Search by meaning** (D33, R36): `semantic.py` — local `paraphrase-multilingual-MiniLM-L12-v2` (fastembed/ONNX, CPU) +
  `sqlite-vec` `message_vec` table in `mail.db` (loaded in `db.connect`; created in code, no migration).
  - Background `Indexer` after start and after every scan; only messages without a vector; re-synced messages keep theirs.
  - `/api/search` modes `smart` (words + meaning, reciprocal-rank fusion per conversation), `exact`, `meaning`;
    results carry `match` (words / meaning / both). `SEMANTIC_MAX_DISTANCE` (0.55) drops weak meaning hits.
  - `/api/settings/semantic` GET / POST; Settings card *Search by meaning* (on/off, N of M learned).
  - Model cache `backend/data/models` (`EMBED_CACHE`); Dockerfile bakes the model in. `EMBED_MODEL=hash` for tests.
  - Tests: `test_semantic.py`.
- **How I reply** (D32, R34): `reply_style.py` learns from the mail you sent.
  - Facts, no AI: reply rate, time to reply, length, greetings, sign-offs and Hebrew share, per audience and person; reply rate by signal (question, To / Cc, internal, VIP, long thread).
  - **Learn my style**: Claude reads up to 60 reply pairs plus 20 unanswered emails, through a structured `ReplyStyle` with no tools.
  - Saved in `reply_profile` (migration 008) and as `writing-learned-*` lessons.
  - Drafts get the overall style plus only the style for the audience being answered (`teach.writing(audience_key, every=False)`, `drafts.build_prompt(..., internal_domains)`).
  - `/api/style` GET, `/api/style/learn` POST; Playbook tab **How I reply** (`ReplyStyle.jsx`).
  - Tests: `test_reply_style.py`; smoke check of the new tab.

## 0.1.3 — 2026-11-29 — scanning in the app, Insights actions, Topics + AI wizard, Teach AI

- **In-app scanning** (user: "an app I will sell someday" — no scripts to click):
  - Top bar `SyncBar`: *Updated N min ago* + **Scan now**; progress (*12 of 40*, phase, Google slow-down notice) while it runs.
  - `refresh.py`: one entry point for app and CLI: history update → catch-up since the last scan date (history expired)
    → first scan of the `SCAN_SINCE` window (default 2026-09-01, resumes).
  - `syncjob.py`: `SyncJob` runs one refresh at a time on a background thread with its own SQLite connection
    (WAL + new `busy_timeout` 15 s in `db.py`); errors become plain messages; per-thread errors go to `scan-errors.log`.
    `AutoRefresh` starts one every `AUTO_SCAN_MINUTES` (default 15, `0` = off), first one ~20 s after start.
  - `/api/sync` GET (state, `last_sync_at`, `next_auto_in`, `gmail_connected`) / POST (409 while running).
  - Scan now reloads the screens at once; an automatic update shows *New mail arrived · Show* instead, so ticked rows
    are not lost mid-review.
  - **Connect Gmail** (`/api/auth/google?gmail=1`): `gmail.readonly` + `access_type=offline`, `prompt=consent`;
    `auth.save_gmail_token` stores `token_readonly.json` only for read-only grants (refuses any other Gmail scope); then
    an update starts. `load_credentials` accepts the extra identity scopes. `auth.finish` now returns `(email, tokens)`.
  - Live mode with a token but no mailbox yet creates the mailbox from `getProfile`.
  - `scan.py --update` uses `refresh.refresh`; `scan.bat` is optional now.
  - Tests: `test_sync_job.py` (new mail via job, one at a time, plain errors, first scan → update), `/api/sync` API test,
    Connect-Gmail scope + token-storage tests, Playwright *Scan now* check.

- **Insights: Handled means handled** (`analysis.py`): a thread whose **newest** message has *0. Handled* leaves
  Overlooked and Waiting on them and goes to a collapsed *Moved to Handled* list; new mail after that brings it back.
  Newsletters (unsubscribe text, never answered) are no longer Overlooked. Quoted history and `____` signature lines are
  stripped from the quote.
- **Gmail labels shown** on every insight card, on the thread page and per message (Inbox, Unread, Starred, Important,
  user labels; categories, Sent and stars hidden).
- **Insight card actions** (Overlooked / Waiting / Long): Comment (shown on the card and the thread), Remove / Restore
  (*Removed* list), Add to topic, Make a task, Mute sender (junk rule + remove). App DB only (`insight_marks`, 002) —
  never Gmail.
- **Topics** (nav "Learned topics" → "Topics"; `topics.py`, `topic_threads`, `topics.category`):
  - Categories (Business opportunity, Customer, Partner, Investor, Vendor, Legal, Personal, Other); list grouped and
    filtered by category, with last contact, people, conversations and *waiting on you*.
  - Topic page **Facts** sheet built from the mail, no AI: first / last contact, last from them / you, people with
    counts, orgs, conversations with labels and state. **Take out** a wrong match; **Change words**.
  - Search words accept `"exact phrases"`; common words (orcanos, re, fwd…) are ignored.
  - **Add to topic** from a conversation creates a topic from just that conversation, plus optional words.
- **AI wizard on a topic** (`wizard.py`, `ai_prompts` + `topic_analyses`, 004): editable, versioned prompts
  (Investment / M&A, Partnership / reseller, New customer lead, Vendor offer, Where it stands); edit for one run, save
  over yours or as new. Each run is kept with the exact prompt and `[n]` links to the emails. `claude-opus-5-5`,
  `fallbacks: default`, emails as data. Server-side web search (`web_search_20260209`) only when *Look up on the web*
  is ticked (default on for Investment and Partnership) — D28. Needs `ANTHROPIC_API_KEY`, else a clear message.
- **Teach AI** (`teach.py`, `teachings` + `teaching_revisions`, 003): a button on Review rows and the thread page;
  shows what the app already knows (earlier teaching, learned topic, email count); saves versioned; *Learn it from my
  mail too* writes a cited brief. Teachings whose term or alias appears are added to every Claude prompt in `<taught>`
  and win over the emails (D30). Playbook → *Taught the AI*.
- `lib.js` Markdown: `_` inside words (e.g. `ANTHROPIC_API_KEY`) no longer turns into italics.
- Migrations 002–004 (002 split: its applied content unchanged, additions in 004 — D29). Live DB backed up to
  `backend/data/backup/mail-before-0.1.3.db` before 004.
- Tests: 60 backend (new `test_sync_job.py`, `test_teach.py`, `test_wizard.py`); `run_tests.bat` passes (backend,
  build, Playwright phone + desktop incl. Teach AI, insight actions, topic wizard, Scan now).

## 0.1.2 — 2026-11-29 — Google sign-in, incremental update

- **Incremental update** (`sync.run_update`, `scan.py --update`; `scan.bat` with no argument):
  - Reads `users.history.list` from the mailbox's `history_cursor` (2 units per page) and re-fetches only the threads it names, tagged new / updated / gone.
  - Re-runs the repeat collapse and moves the cursor forward.
  - The cursor is saved only when a full date-window scan **finishes**, so an interrupted scan still resumes by date.
  - No cursor, or Gmail answers 404 (older than about a week), raises `HistoryExpired`; the scan then falls back to the window scan (`--since 2026-09-01`).
  - `FakeGmail` tracks a per-message `historyId`, plus `history_floor` and `external_relabel` test hooks.
  - Tests: `test_update.py`.

- `auth.py`: **Sign in with Google** for the web app.
  - Scopes `openid email` only, no Gmail access.
  - Uses the same Desktop client as the scan (`backend/secrets/client_secret.json`).
  - Loopback redirect back to `FRONTEND_URL/` (default `http://localhost:3040/`), with PKCE S256 and a signed `om_oauth` state cookie (10 min).
  - The frontend posts the code to `/api/auth/google/finish`, and the backend swaps it for an ID token.
  - Checks `aud`, `iss`, `email_verified` and `exp`.
  - Only the mailbox owner can sign in (plus `ALLOWED_EMAILS`).
  - Session is the signed cookie `om_session` (`email|expiry|hmac`, 30 days). The key is in `backend/secrets/session_key` or `SESSION_SECRET`.
- `main.py`:
  - Live mode starts with Google sign-in **or** `APP_ACCESS_KEY` (the key is now optional).
  - `/api/health` reports `google_sign_in` / `key_sign_in`.
  - New endpoints `/api/auth/google`, `/api/auth/google/finish`; `/api/logout` clears both cookies.
- Login screen: **Sign in with Google** button, with the key form shown only when a key is set.
- `run_dev.bat`:
  - With no argument it opens the scanned mailbox (`backend/data/mail.db`) when one exists.
  - `run_dev.bat demo` opens the demo mailbox.
  - It refuses live mode with neither a client file nor a key.
- Known limit: Google redirects to `localhost`, so on the phone (LAN address) sign in with the access key.
- Settings: **Sign out** (live mode).
- Tests: 41 (new `test_auth.py` (session tamper / expiry, identity-only scopes, owner-only finish, bad state) and `test_update.py`). `run_tests.bat` passes (backend, build, Playwright phone and desktop).

## 0.1.1 — 2026-11-28 — first real-mailbox scan

- `scan.bat` defaults to **Sep 1, 2026 → today** (`--since`); `scan.bat <date>` and `scan.bat year <yyyy>` for other windows.
- Scan **resumes** (skips conversations already in `mail.db`; `--fresh` to re-read).
- `gmail/live.py`: adaptive pacing (start 40 quota units/s, halve on every rate-limit refusal, +25% after 300 clean
  calls, max 120), honours `Retry-After` / "Retry after <time>", logs Google's error reason; network errors retried.
  Found live: Gmail answered `403 rateLimitExceeded` after ~50 fast `threads.get format=full` calls.
- Per-thread failures are skipped and logged to `backend/data/reports/scan-errors.log` (thread id, error, code location).
  Crashes go to `scan-crash.log`. The scan window pauses at the end.
- Fix: `run_dev.bat` passed `GMAIL_MODE="fake "` (trailing space) → backend refused to start → Vite proxy
  `ECONNREFUSED`. Quoted the `set`; backend trims the value. `--reload-dir app` so DB writes don't trigger reloads.
- Demo mode DB is in memory (tests and the dev server collided on `fake.db` → PermissionError).
- Tests: 35 (new `test_live_pacing.py`).

## 0.1.0 — 2026-11-28 — first working version

- **Review**: today / 7 days / all Inbox; one row per conversation (newest eligible Inbox message); suggested action,
  priority and reason; bulk select; preview of exact message IDs; approve with one-time token; skip if the thread
  changed; Activity history. Actions: draft reply, follow up (task), keep, keep latest / handle earlier, Handled, Trash.
- **Thread view**: full conversation, account context, people (VIP, notes), linked tasks, reply / reply-all draft.
- **Read-only scan** (`scan.bat`): a year of mail via `gmail.readonly`; junk / promotions / automatic / repeats left out;
  latest kept; Markdown insights report.
- **Insights**: overlooked, waiting on them, long or split conversations, people behaviour, your habits, noise.
- **CRM**: organizations by domain (type, owner, notes, history by year), people (VIP, notes, last contact).
- **Tasks**: P1–P3, Open / Waiting / Done / Canceled, due date, waiting on.
- **Search**: FTS5 with from: / account: / before: / after:.
- **Playbook**: sender rules, VIP, tone / treatment / spam / people pages with versions, Markdown export / import.
- **Learned topics**: cited Claude briefs with versions and staleness.
- **Safety**: fake Gmail by default; single write path (guard); live switch; never sends email; 31 backend tests +
  Playwright phone / desktop smoke test.
- Mobile-friendly UI with bottom navigation; short hints on every screen; in-app Help; release notes in Settings.
- Scripts: `run_dev.bat`, `scan.bat`, `run_tests.bat`, `deploy.bat` (Fly.io, not set up yet).
