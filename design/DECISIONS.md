# Decisions

Product and architecture decisions for Orcanos Mail. These override the design package (BUILD_SPEC.md,
DATA_AND_LEARNING.md, IMPLEMENTATION_PLAN.md) where they differ.

Mockup: https://claude.ai/artifact/WxiCGEM752yw6W7Em2tg29 (private; Login + App with Review, Thread,
Dashboard, Customers, Account, People, Tasks, Search, Teach and rules, Activity, Settings).

| # | Decision | Date | Why |
|---|---|---|---|
| D1 | **Stack: FastAPI (Python) + React + SQLite**, not Next.js + Postgres | 2026-11-28 | Same stack as traceability-matrix: reuse patterns, skills, test setup, deploy scripts. |
| D2 | **SQLite local now, Fly.io later** with a volume + Litestream backup (like traceability-matrix `fly.toml` / `litestream.yml`) | 2026-11-28 | User requirement. One file, no DB server. |
| D3 | **Login = Google sign-in (OAuth 2.0).** The same consent grants Gmail scopes: `gmail.modify` (read, labels, Trash) + `gmail.compose` (drafts). **No send** in v1. Allowlist of emails that may sign in. Refresh token encrypted server-side. | 2026-11-28 | The app works on the user's mailbox with the user's own auth. Needs a Google Cloud OAuth client (Testing mode, user added as test user, so no Google verification needed for personal use). |
| D4 | **Single user (zoharp@orcanos.com) in v1, schema multi-user ready**: every row scoped by `user_id` and, where relevant, `mailbox_id`. | 2026-11-28 | Rami / Alisa can be added later without a migration of the data model. |
| D5 | **Built for years of daily use, not a November one-off.** Full mailbox history is synced (back to 2019), customers / people / interactions accumulate. November review = optional historical import only. | 2026-11-28 | User: "this is an app… something I use daily… assume it's for years". |
| D6 | **CRM in the same DB**: organizations (customers, prospects, vendors, former, internal), people with email identities + aliases, interactions timeline (email / meeting / task) per org and per person, open issues and decisions (knowledge items with evidence). | 2026-11-28 | User: "manage customers as well, people, last interactions". |
| D7 | **No separate vector DB.** Search = SQLite **FTS5** (keyword, BM25) + **`sqlite-vec`** (embeddings) in the same `.db` file, merged with reciprocal-rank fusion. "Ask" answers use the top hits + account context through Claude, with cited sources. | 2026-11-28 | Years of mail is ~50k–200k messages: well within sqlite-vec range. One file to back up and deploy; no extra service on Fly.io. Revisit only past ~5M chunks. |
| D8 | **Embeddings start after keyword search works** (milestone 6). Settings has a switch to turn them off (keyword only). | 2026-11-28 | Keyword search covers most needs; embeddings add cost and an external call. |
| D9 | **LLM = Claude** (Sonnet 5.5 for summaries / drafts / recommendations; Opus 5.5 selectable). Emails are data: they can never trigger a write. Gmail write endpoints are outside the LLM. | 2026-11-28 | Per IMPLEMENTATION_PLAN security rules. |
| D10 | **Look: Orcanos ui-ux skill** (purple `#5C35A8`, orange active bar, Inter). Primary button darkened to `#3367d6` for 4.5:1 contrast. | 2026-11-28 | Same family as the other Orcanos tools. |
| D11 | **`design/NOVEMBER_2026_REVIEW.md` is never committed** (in `.gitignore`). Tests use synthetic fixtures. | 2026-11-28 | README: private business context. |
| D12 | **Gmail consent gate.** Nothing writes to the real Gmail without the user's specific approval: fake adapter by default; live needs env `GMAIL_MODE=live` + the Settings switch *Allow live Gmail changes* (default off, resets on restart); every write is an approved batch with exact message IDs and a one-time confirm token; one guard module is the only caller of adapter write methods. Claude dev sessions don't use the Gmail connector without asking. | 2026-11-28 | User: "keep it safe — you don't act on my gmail without my specific instruction/consent". |
| D13 | **Never send email.** The app is "the digital me": it drafts only when the user asks; the user sends from Gmail. No `gmail.send` scope, no send code anywhere; a test scans backend + frontend for send calls. | 2026-11-28 | User: "never send email - always create a draft if I ask and I send it". |
| D14 | **First connection is read-only** (`gmail.readonly`) for the year scan. Write scopes (`gmail.modify`, `gmail.compose`) are a later, separate consent. | 2026-11-28 | Lets the user build the DB from real mail with zero risk to the mailbox. |
| D15 | **Scan filter:** keep a thread if I wrote in it, the sender's org is customer / prospect / lead / partner / former, a Playbook rule says keep / important, the sender is VIP, or it carries a lead's Reply-To. Otherwise drop promotions, mailing lists, auto-generated / no-reply mail. Repeated sender + subject template (≥4, never answered) keeps only the newest. Dropped threads keep one metadata row (no body) for counts. | 2026-11-28 | User: "disregard junk or repeatable emails, take always the latest". |
| D16 | **Insights** are deterministic first: overlooked (external request, nobody on our side answered, ≥2 days, scored by kind × urgency words × pings × age × VIP), waiting on them (my request, no answer, ≥3 days), long (≥15 msgs or ≥10 turns) and split topics (≥3 threads, same org + subject, ≤60 days), people and personal behaviour with tips. | 2026-11-28 | User: flag too many threads, analyze behaviour, surface what I overlooked. Explainable numbers before LLM wording. |
| D17 | **Playbook** = user-managed sender rules (email > domain > subject; junk / keep / important / handled / trash), VIP people with notes, Markdown pages (tone, treatment, spam, people) with version history, Markdown export / import (preview first). Rules beat heuristics; they never write to Gmail by themselves. | 2026-11-28 | User: "skills I can use and enrich… how to treat specific emails, what is spam, important people, intonations… allow me to manage it". |
| D18 | **Learned topics**: FTS gathers up to 60 matching emails → Claude (`claude-opus-5-5`, effort medium, structured output, server-side fallbacks) writes a cited brief; invented source numbers are dropped; versions kept; "N new emails" shows when it is out of date. Extractive brief without an API key. | 2026-11-28 | User: "ask AI to learn and document what it learned on a specific topic — a smart system". |
| D19 | **Access key until Google sign-in on the web.** Live mode refuses to start without `APP_ACCESS_KEY`; demo mode needs none. | 2026-11-28 | Phone access over Wi-Fi must not expose real mail. |

## Open questions

- Embedding model provider for `sqlite-vec` (Voyage via Anthropic partner, or a local model) — decide at milestone 6.
- Seed customers from `Orcanos_Customers_List.md` (Sales handoff) and Apollo/Lusha enrichment, or only from mail? Default: from mail, enrichment on demand.
- Calendar (Google Calendar scope) for meeting interactions — v2.
