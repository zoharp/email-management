# Google sign-in (OpenID Connect) + in-app Connect Gmail

This is how Orcanos Mail does web sign-in (`backend/app/auth.py`, endpoints in `main.py`). Normal sign-in grants **no
Gmail access**. **Connect Gmail** (`/api/auth/google?gmail=1`) is a separate, explicit consent for read-only Gmail.

## Calls
| Step | Request | Notes |
|---|---|---|
| Authorize | Browser → `GET https://accounts.google.com/o/oauth2/v2/auth?client_id&redirect_uri&response_type=code&scope=openid email&state&prompt=select_account&code_challenge&code_challenge_method=S256` | `state` + PKCE verifier kept in a signed, httponly `om_oauth` cookie (10 min). |
| Token | `POST https://oauth2.googleapis.com/token` form `code, client_id, client_secret, redirect_uri, grant_type=authorization_code, code_verifier` | Returns `id_token` (JWT). Direct TLS call to Google, so the payload is trusted without verifying the signature (OIDC Core 3.1.3.7). Still check `aud == client_id`, `iss ∈ {https://accounts.google.com, accounts.google.com}`, `email_verified`, `exp`. |

## Connect Gmail (read-only, offline) — `?gmail=1`
- Same authorize URL plus `scope=openid email https://www.googleapis.com/auth/gmail.readonly`, `access_type=offline`,
  `include_granted_scopes=true`, `prompt=consent select_account` (`consent` is what makes Google return a
  `refresh_token` again after the first grant).
- Token response: `access_token`, `refresh_token`, `scope` (space-separated, includes `openid`,
  `https://www.googleapis.com/auth/userinfo.email`, `gmail.readonly`), `id_token`.
- `auth.save_gmail_token` writes `backend/secrets/token_readonly.json` in google-auth's authorized-user format
  (`token, refresh_token, client_id, client_secret, token_uri, scopes`) **only** if `gmail.readonly` was granted with a
  refresh token, and **refuses** if any other Gmail scope is in the grant.
- `gmail/live.load_credentials` tolerates the identity scopes (`IDENTITY_SCOPES`) next to `gmail.readonly`; it loads
  with `scopes=[gmail.readonly]`, and the refresh narrows to that (Google allows a subset on refresh).
- After saving, the app reconnects the adapter and starts an update (`syncjob.SyncJob`).
- Internal consent screen: `gmail.readonly` is a *restricted* scope — fine for an Internal (Workspace) app; selling to
  other domains needs Google's OAuth verification + security assessment.

## Which client
- Reuse the **Desktop** ("installed") client from `client_secret.json`.
- Desktop clients accept any **loopback** redirect (`http://localhost:<port>/`, `http://127.0.0.1:<port>/`) without registering it.
- The app redirects to `FRONTEND_URL/` (Vite on 3040). The page posts `code` + `state` to `/api/auth/google/finish`.
- **Limit:** a LAN address (a phone at `http://192.168.x.x:3040`) is not loopback, so Google rejects it. Use the access-key fallback, or a **Web** client with registered URIs once deployed.
- Internal consent screen (Workspace): only the org's accounts can pick.

## Session
- Cookie `om_session = "<email>|<expiry>|<hmac-sha256>"`, 30 days, httponly, SameSite=Lax.
- Key: `SESSION_SECRET` env or `backend/secrets/session_key` (created on first use). Delete it to sign out every browser.
- Allowlist: the scanned mailbox's owner plus `ALLOWED_EMAILS`.

## Status
- Unit-tested with a stubbed token endpoint (`tests/test_auth.py`: tamper, expiry, identity-only scope, stranger refused,
  bad state, Connect Gmail asks read-only + offline, token stored only for read-only grants).
- Sign-in **verified live** 2026-11-29 (owner account, Desktop client, `http://localhost:3040/`).
- Connect Gmail **not yet run live** (the existing scan token was used).
