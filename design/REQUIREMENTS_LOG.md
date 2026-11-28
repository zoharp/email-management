# Requirements log

Every instruction the user gives, in order, with its status. Check this before saying a milestone is done.
Status: **done** · **in progress** · **planned** (milestone) · **gated** (needs the user's go-ahead).

| # | Date | Request (user's words, short) | How it is met | Status |
|---|---|---|---|---|
| R1 | 11-28 | Email management system with login, use my Gmail auth | Google sign-in + Gmail OAuth (D3) | done (read-only scan + access key); Google web sign-in + write consent planned |
| R2 | 11-28 | Follow the design folder, ask questions, build a mockup | Mockup canvas https://claude.ai/artifact/WxiCGEM752yw6W7Em2tg29 | done |
| R3 | 11-28 | Work like the traceability-matrix project | CLAUDE.md, DECISIONS, docs layout, bat files, release notes, validation | done: CLAUDE.md, DECISIONS, CHANGELOG, release notes, bat files, tests |
| R4 | 11-28 | SQLite DB, local now, Fly.io later | D2 | done locally; Fly.io files ready, not deployed (gated) |
| R5 | 11-28 | Manage customers, people, last interactions | organizations / people / interactions (D6) | done: Customers, account history by year, People |
| R6 | 11-28 | Use skills; smart search; vector DB? | FTS5 + sqlite-vec, no separate vector DB (D7); Gmail API skill | done: FTS5 search, gmail-api skill; sqlite-vec planned (M6) |
| R7 | 11-28 | Daily use for years, not a November one-off | D5; fixtures span the year | done (design) |
| R8 | 11-28 | Never act on my Gmail without specific instruction / consent | D12, guard, fake by default, tests | done: D12 + D14, guard, tests |
| R9 | 11-28 | Build the DB: scan all 2026 mail (Inbox + Handled), skip junk and repeats, always take the latest | `scan` CLI, read-only scope, classify + collapse_repeats | done (code + tests on synthetic data); waiting on the user's Google client to run on real mail |
| R10 | 11-28 | Flag mail with too many threads | Long threads (≥15 messages / ≥10 turns) and topic split across ≥3 threads | done |
| R11 | 11-28 | Analyze people's behaviour and my behaviour, to communicate better | analysis.people / analysis.me with tips | done |
| R12 | 11-28 | Surface important issues I overlooked | analysis.overlooked (scored) | done |
| R13 | 11-28 | Mobile friendly, open on my phone | Responsive UI; dev server on LAN; Fly.io later | done: phone layout tested at 390px; LAN access in run_dev.bat |
| R14 | 11-28 | Short help hints on screen + built-in help file | Hint line per screen; Help screen from `user-manual/HELP.md` | done: Hint on every screen + Help screen |
| R15 | 11-28 | "Document" = all: md files, skills, release notes, help — like trace matrix | CLAUDE.md → *Document* section | done (rule) |
| R16 | 11-28 | run_dev.bat and deploy.bat like trace matrix | root .bat files; deploy is never run without approval | done: run_dev, scan, run_tests, deploy (deploy gated) |
| R17 | 11-28 | Skills I can manage: how to treat emails, spam, important people, tone | Playbook: sender rules, VIP people, pages (tone / treatment / spam / people), Markdown export | done: Playbook screen + API + Markdown export/import |
| R18 | 11-28 | Digital me. Never send email. Draft only when I ask; I send | No send scope, no send code (test), drafts only on request (D13) | done: D13 + no-send test |
| R19 | 11-28 | Make sure everything I write is not overlooked | This log + "Waiting on them" (my sent requests with no reply) | done: this log + Waiting on them |
| R20 | 11-28 | GitHub: github.com/zoharp/email-management | remote set; push only on approval | gated |
| R22 | 11-28 | For now just local | No Fly.io deploy; deploy.bat stays unused until the user says so | done (rule) |
| R21 | 11-28 | Ask AI to learn a topic and document what it learned — a smart system | Learned topics: cited Claude briefs, versions, staleness (D18) | done |
