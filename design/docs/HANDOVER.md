# Handover — first setup and scan (2026-11-29)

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
