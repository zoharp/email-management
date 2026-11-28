# Deployment

## Local (now)

| Script | What it does |
|---|---|
| `run_dev.bat` | Demo mode (synthetic mailbox). Backend 8040, frontend 3040, reachable from your phone on the same Wi-Fi. |
| `run_dev.bat live` | Your scanned mailbox (`backend\data\mail.db`). Requires `set APP_ACCESS_KEY=...` first. |
| `scan.bat [year]` | Read-only Gmail scan → `backend\data\mail.db` + `backend\data\reports\insights-<year>.md`. |
| `run_tests.bat` | Backend tests + frontend build + browser smoke test (phone and desktop) on port 8049. |
| `deploy.bat` | Fly.io deploy behind a typed DEPLOY confirmation and all tests. **Not set up yet.** |

## Fly.io (later) — one-time setup, needs the user's go-ahead

1. `fly apps create orcanos-mail` and `fly volumes create mail_data --size 3 --region iad`.
2. `fly secrets set APP_ACCESS_KEY=<long secret> ANTHROPIC_API_KEY=<key>` (until Google sign-in replaces the key).
3. Optional backup: `fly storage create` (sets BUCKET_NAME and S3 secrets; Litestream turns on by itself).
4. Upload the scanned DB once: `fly ssh sftp shell` → `put backend/data/mail.db /data/mail.db`.
5. `deploy.bat`.

Open: Gmail access from the server needs the web OAuth flow (milestone 2b) — until then the server serves the
scanned DB and Review previews need a local run.
