# Google setup

**Status (2026-11-28): done.** Project `email-management` · Gmail API on · consent screen **Internal** (orcanos.com
Workspace — only orcanos.com accounts, no Google review, no 7-day token expiry) · scope `gmail.readonly` only ·
Desktop client "email-management scan" · file at `backend\secrets\client_secret.json` · signed in
(`backend\secrets\token_readonly.json`).

## How it was done (to redo on another account)

1. https://console.cloud.google.com/ → **New project** (`email-management`) → select it.
2. Search **Gmail API** → **Enable**.
3. Search **OAuth consent screen** (Google Auth Platform) → **Get started**: app name, support email →
   Audience **Internal** (if greyed out: External, then add yourself under Audience → Test users; the login then
   expires every 7 days) → contact email → agree → **Create**.
4. **Data Access → Add or remove scopes** → tick only `.../auth/gmail.readonly` → Update → **Save**.
   (Later write access: `gmail.modify` + `gmail.compose`. Send from the app: `gmail.send`, D70, only if
   Google refuses the scope when you click Allow sending.)
5. **Clients → Create client** → **Desktop app** → name → **untick "Use this client for an AI-powered agent"** →
   Create → **Download JSON** before closing the dialog (the secret is shown once).
6. Save it as `backend\secrets\client_secret.json` (git-ignored).
7. Run `scan.bat`; a browser asks for read-only access → Allow. Settings can take a few minutes to apply after
   creation ("invalid_client" → wait and retry).

Sign out of the scan: delete `backend\secrets\token_readonly.json`; revoke at https://myaccount.google.com/permissions.

## App sign-in (0.1.2): no extra setup

**Sign in with Google** in the app uses the same Desktop client.
- It asks only for `openid email`, which is identity, not Gmail.
- Google returns the browser to `http://localhost:3040/`. Desktop clients accept any loopback port, so you don't register a redirect URI.
- Another frontend address: set `FRONTEND_URL`.
- More allowed users: `ALLOWED_EMAILS=a@x,b@y`.

The session key is created on first use at `backend\secrets\session_key`. Delete the file to sign out every browser.
