# Changelog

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
