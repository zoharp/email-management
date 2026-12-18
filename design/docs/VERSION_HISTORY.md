# Version history (one line per release, moved out of CLAUDE.md 2026-12-14)
Full notes: `release_notes.json`, `CHANGELOG.md`.

### Current version
- 0.1.104 (2026-12-17): Side menu folds, email under logo, cost box pinned (R239); search reads your question (R238); Handled in topics (R237); dates on Review cards (R236).
- 0.1.103 (2026-12-14): Review / Home no longer fail when the app opens: one DB connection per API thread (R109, R235).
- 0.1.102 (2026-12-14): Documentation for R215 / R216 (0.1.86, D111); no app change.
- 0.1.101 (2026-12-14): Gmail star types verified live, Help on stars (R234); no code change.
- 0.1.100 (2026-12-14): Prospect page marks Prospects in the side menu; ✓ Now a customer / ↩ Back to prospect (R233).
- 0.1.98 (2026-12-14): Documentation for 0.1.90 / 0.1.91 (D109); no app change.
- 0.1.97 (2026-12-14). Review keeps your place after a send + Move to Handled (R225).
- 0.1.97 (2026-12-14): Review keeps your place after a send + Move to Handled; Sent message as a toast (R225).
- 0.1.96 (2026-12-14): Replies go out as HTML; formatting bar and formatted paste in the reply box (R231, D108).
- 0.1.95 (2026-12-14): Company logo and colour on To / Cc (R230, D107).
- 0.1.94 (2026-12-14): A stopped Gmail update resumes where it stopped (R229).
- 0.1.93 (2026-12-14): Home Momentum charts: backlog growing or closing (R228, D106).
- 0.1.92 (2026-12-14): Gmail update reads your Inbox of Review's period first (R227, D105).
- **App:** `0.1.91` (2026-12-11). Reply box Cc shows the current Cc, × removes (R224).
  0.1.90: Only Inbox mail: Gmail label-only changes always read, deleted-for-good leaves the Inbox, Home updates on open (R223).
  0.1.89: Help: how Write with AI reads what you type (R218, D104).
  0.1.88: Review topic chips on the right of the Order by line (R222).
  0.1.87: Review: the *N conversations with a task marked Done* line opens their list (R221).
  0.1.86: Note on an email (R219), faithful AI drafts (R218), own signature links left out (R217),
  Move to Handled per sent email (R215), Inbox wins over 0. Handled (R216), topic Conversations tab.
  0.1.85: Data sources: links kept with name + description, ＋ Source, 🔗 Data source in Reply (R214, D102).
  0.1.84: Links found in mail: conversation summary, company + person pages (R213, D101).
  0.1.83: Status + notes on a company's / prospect's people (R212).
  0.1.82: A done Remind me task closes its reminder (R211).
  0.1.81: Versions + CS codes marked grey; Playbook → Text marks lists every mark (R210).
  0.1.80: ＋ Rule can add mail to a topic (R209).
  0.1.79: Whole dates + all money marked in summaries; amounts written in full, `amounts.py` (R208).
  0.1.78: Deal tab for prospects: structure, terms, terms history (R207, D100).
  0.1.77: Topic page smoke checks + Help (R206).
  0.1.76: AI drafts don't repeat what the sender wrote, add nothing not asked (R205).
  0.1.75: AI wizard result → 📌 Pick key facts / 📌 per line / Use these questions; Ask the AI fields table (R204, D99).
  0.1.74: Review Send row sends through the one send step, `approveSend` in `Reply.jsx` (R203, D98).
  0.1.73: Phones and addresses coloured with an icon everywhere, map icon → Google Maps (R202).
  0.1.72: Topic page like a company page: tabs, Ask the AI instructions answered by the brief, Key facts, ＋ Add task, wizard ＋ New prompt (R201, D96).
  0.1.71: Review *Draft reply* uses Improve / Polish and teaches the writing guide (R200).
  0.1.70: Sender rules on words in the email text, optionally from one sender (R199, D95).
  0.1.69: AI drafts: Improve / Polish only, comment + Rewrite, Playbook → Writing guide learns from comments via suggestions you accept (R198, D94).
  0.1.68: Key facts: money, dates, names, standards / regulations / submissions marked (R197).
  0.1.67: Review cards list the attachments of the whole conversation, 📎 N on the From line (R196).
  0.1.66: Key facts & links on company and person pages, 📌 from the summaries (R195, D93).
  0.1.65: Review → Draft reply: Reply all, ＋ Add people, *Send and move to Handled* instead of a draft (R192).
  0.1.64: Hints: a ⓘ next to the title, card on hover / tap, never closed (R191).
  0.1.63: People: Status (Active / Not active) + notes from the grid (R189, 039).
  0.1.62: Person page in tabs; role / phone / website / address from their signature; *What to know* summary (R188, D91).
  0.1.61: Company page: real tabs, People tab as a sortable table with Role (R186).
  0.1.60: Prospects hint + Help, D90 (R185).
  0.1.59: Side menu Relationships → Prospects (R184).
  0.1.58: Summary marks (R176) checked by the smoke test + D89 (R182).
  0.1.57: Smaller ✓ Handled / 🗑 Trash, broken symbols fixed, company page tabs (R180, R181).
  0.1.56: Hint over the Review topic chips + smoke check (R179).
  0.1.55: Review topic chips: show / hide cards by topic (R179, logged as R177); summaries mark dates,
  money, names, open items can be struck out (R176); task's company as a 🏢 tag; smoke checks the customer tag (R178).
  0.1.54: Help → Review: every card is still in the Inbox; why a card comes back, *N in Inbox* (R177).
  0.1.53: Sales hints on Review and the Sales topic page (R175); phone: Review cards no
  longer scroll sideways.
  0.1.52: To me / Cc tag on every conversation and email; Cc / group one priority lower in
  Review and Home (R173, D88).
  0.1.51: Hints on saving Claude cost: Claude usage, Settings → Claude models, Review;
  side tile *Daily limit reached* (R172).
  0.1.50: 3-month line on Review cards (R166, `YearLine.jsx`); quick ✓ Handled / 🗑 Trash (R163);
  customer tag + Customer summary (R168, D86); Sales finder (R165, D84); Claude costs less + daily limit (R167, D85);
  Haiku / Sonnet defaults with hints (R169, D87); topics on tasks (R170).
  0.1.49: Payment emails with a stub text part: amount + card found (R161, D82),
  amounts highlighted on Review cards; attachments open online (R160).
  0.1.48: Add to topic: **Remove** next to *Added ✓* (R158).
  0.1.47: Review / Home: *today* in bold on yellow (R157).
  0.1.46: Tasks show the last email date (R155); Move to Handled when done (R154); Review Select for
  Handled (R153); attachments (R152); replies keep the conversation (R151); Claude models per feature (D81); scan panel.
  0.1.45: Review leaves out mail already in Trash / Spam / Handled, quick Gmail update on open (R148).
  0.1.44: Star types as in Gmail (R147, D80); *Starred* tag replaced by the icon.
  0.1.43: See who wrote: From on Review cards, conversations and company History (R145);
  star / unstar (R144, D79), Undo (R142, D78), ＋ Rule on a card (R140), topic icons (R143), task label toggle (R141), Search order (R139).
  0.1.42: Review remembers the picked action (R136, D77), Approve and run in the background (R137, D76),
  Already Replied (R133, D75), task details + notes (R134, R135), topic labels on every email list (R132).
  0.1.41: Forward an email (R130, D74); formatted email fixes: Hebrew forwards, `100vh` (R131, D72).
  0.1.40: Send a reply + Move to Handled (D70, D73), Reply on Review cards, To can be changed,
  email groups, formatted email (D72), Review Order by + topics, background Create, own categories, pearl scrollbar (D71).
  0.1.39: Star icons on Customers, Activity, split-topic cards; failed load retried (R81, R118).
  0.1.38: Home (023), Review (edit draft, Keep latest only, D68), conversation newest first + fold,
  logo cache (R88), star types. Not in it: Send email (024, other session, Unreleased).
  0.1.37: Suggested company types: ✕ survives Ask Claude (D67, R109).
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
