# Deployment

## Local (now)

| Script | What it does |
|---|---|
| `run_dev.bat` | Your scanned mailbox (`backend\data\mail.db`) → **Sign in with Google**. Falls back to demo if nothing is scanned yet. Backend 8040, frontend 3040, reachable from your phone on the same Wi-Fi. |
| `run_dev.bat demo` | Demo mode (synthetic mailbox, in memory, no sign-in). |
| Claude API key | From the Windows `ANTHROPIC_API_KEY` variable (machine-wide; same as traceability-matrix). Override for this app only: one line in `backend\secrets\anthropic_key.txt` (git-ignored), read by `run_dev.bat`. Never put the key in a `.bat`. |
| `set APP_ACCESS_KEY=...` then `run_dev.bat` | Adds a key sign-in, needed on the phone because Google sign-in redirects to `localhost`. Optional on the computer. |
| `scan.bat` | **Optional** — the app scans by itself (Scan now, every 15 min; see D26; older mail: People dashboard → **Scan earlier mail**, D55). Read-only. After a complete scan: **update** = only what changed (Gmail history). Before that, or if more than about a week has passed: scan **Sep 1, 2026 → today**, resuming where it stopped → `backend\data\mail.db` + a report in `backend\data\reports\`. `scan.bat 2026-10-01` from a date · `scan.bat year 2026` whole year. Window stays open at the end. |
| `run_tests.bat` | Backend tests + frontend build + browser smoke test (phone and desktop) on port 8049. |
| Search by meaning | Local model, no key. Downloaded once (~240 MB) into `backend\data\models` (git-ignored); the app learns all mail in the background after start (~18 min the first time). `SEMANTIC=off` = words only; `EMBED_CACHE` = other model folder; `SEMANTIC_MAX_DISTANCE` (0.55) = how loose meaning matches may be. If a download breaks, the app fetches it again by itself. |
| `deploy.bat` | **Release to GitHub, nothing to type** (modelled on traceability-matrix): version check (`release_notes.json` = `frontend/package.json` = `main.py` `VERSION`) → `run_tests.bat` → `git add -A` + commit *"Orcanos Mail &lt;version&gt; - &lt;title&gt;"* from the top release note → push whenever the branch is ahead of `origin` (also when the tree was already clean). Fly.io step skipped (local only). `deploy.bat --no-tests` skips the tests; `deploy.bat --fly` adds the Fly deploy + health check once the setup below is done. Don't run it while another session is editing or testing (its `run_tests.bat` kills the port-8049 test server). |

## Fly.io (later) — one-time setup, needs the user's go-ahead

1. `fly apps create orcanos-mail` and `fly volumes create mail_data --size 3 --region iad`.
2. `fly secrets set APP_ACCESS_KEY=<long secret> ANTHROPIC_API_KEY=<key>` (until Google sign-in replaces the key).
3. Optional backup: `fly storage create` (sets BUCKET_NAME and S3 secrets; Litestream turns on by itself).
4. Upload the scanned DB once: `fly ssh sftp shell` → `put backend/data/mail.db /data/mail.db`.
5. `deploy.bat --fly`. The image already contains the search-by-meaning model (`EMBED_CACHE=/app/models`), so a machine never
   downloads it; the vectors travel inside `mail.db`. Give the machine 1 GB of RAM.

Open: Gmail access from the server needs the web OAuth flow (milestone 2b) — until then the server serves the
scanned DB and Review previews need a local run.
