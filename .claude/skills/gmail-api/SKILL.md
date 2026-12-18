---
name: gmail-api
description: Gmail REST API (v1) as used by Orcanos Mail — OAuth scopes, read calls for a year scan (messages.list, threads.get, labels, profile, history), the approval-gated write calls (modify labels, trash, drafts), threading headers, quotas, messages.send (one approved email at a time), and the consent rules. Use when writing or debugging code that calls gmail.googleapis.com.
---

# Gmail API (v1) — Orcanos Mail

Base: `https://gmail.googleapis.com/gmail/v1/users/me` · auth: `Authorization: Bearer <access token>` from an
installed-app (Desktop) OAuth client (`google-auth-oauthlib` `InstalledAppFlow.run_local_server`). Project code:
`c:\AI Projects\email-management\backend\app\gmail\` (`live.py` read-only adapter, `guard.py` the only write path).

## Hard rules (user, 2026-11-28)
- **Send only what the user approved** (2026-11-30, replaces "never send"): `messages.send` with the separate `gmail.send`
  token, one email per approval, never retried. Never `drafts.send`. Claude in a dev session never sends on the live mailbox.
- **No action on the user's real mailbox without their specific consent** — this includes Claude's own Gmail
  connector (`mcp__claude_ai_Gmail__*`) in dev sessions.
- Start read-only (`gmail.readonly`); write scopes are a separate, explicit consent.

## Scopes
| Scope | Gives | Used for |
|---|---|---|
| `https://www.googleapis.com/auth/gmail.readonly` | read everything, no changes | year scan (`scan.bat`) — **in use** |
| `https://www.googleapis.com/auth/gmail.modify` | read + labels + Trash (no permanent delete, no send… but see note) | Handled label, Trash — planned |
| `https://www.googleapis.com/auth/gmail.compose` | create / update drafts (**also allows send — the app must never call it**) | reply drafts — **built 0.1.4 (D31)**: Settings → *Allow drafts* (`/api/auth/google?drafts=1`, offline, **no** `include_granted_scopes`) → own token `backend/secrets/token_compose.json`, never merged with the read token. Google's consent text says "Manage drafts and send emails" (there is no drafts-only scope). |
| `https://www.googleapis.com/auth/gmail.send` | send only, no reading | Send a reply (Orcanos Mail D70): Settings → *Allow sending* (`/api/auth/google?outgoing=1`) → own token `token_send.json`. It cannot call `threads.get`: read with the read token. If Google refuses the scope, add it under *Data access*. |
Note: `gmail.modify` technically also allows sending; the app's guarantee comes from having no send code (tested).

## Read calls (verified: shapes match the fake adapter; live run pending the user's OAuth client)
| Call | Request | Response used |
|---|---|---|
| `users.getProfile` | `GET /profile` | `emailAddress`, `historyId`, `messagesTotal` |
| `users.labels.list` | `GET /labels` | `labels[{id,name,type}]` — resolve `0. Handled` by **name** → account-specific id (`Label_…`) |
| `users.messages.list` | `GET /messages?q=after:2026/01/01 before:2027/01/01 -in:spam -in:trash -in:chats&maxResults=500&pageToken=` | `messages[{id,threadId}]`, `nextPageToken` — dedupe threadIds |
| `users.threads.get` | `GET /threads/{id}?format=full` | `messages[]` each with `id, threadId, labelIds, internalDate (ms, string), snippet, payload{headers[], mimeType, body.data, parts[]}` |
| `users.messages.get` | `GET /messages/{id}?format=full` | One message, same shape as in `threads.get`. Used for the formatted view (Orcanos Mail D72, `mailhtml.py`), one try without pacing. 5 units. 404 = no longer in Gmail. Scope `gmail.readonly`. Tested on the fake adapter only; live run pending. |
| `users.messages.attachments.get` | `GET /messages/{id}/attachments/{attachmentId}` | `{size, data}` (base64url). For embedded pictures: match the part's `Content-ID` header (without `<>`) to `src="cid:..."`. A large body can also be an `attachmentId`. Do not store attachment ids, they are per read. Tested on the fake adapter only. |
| `users.history.list` | `GET /history?startHistoryId=<cursor>&maxResults=500&pageToken=` | `history[].messages[{id,threadId}]`, `historyId` (new cursor), `nextPageToken`. **In use (0.1.2)**: `sync.run_update` (via `refresh.py`: app Scan now, auto-update every 15 min, `scan.bat`) re-fetches only those threads with `threads.get`. A **404** means the cursor expired (about a week) → fall back to the date-window scan. Cursor = `getProfile.historyId` saved only after a **complete** window scan. Verified against the fake adapter only; live run pending. **Read the typed lists** (`messagesAdded`, `messagesDeleted`, `labelsAdded[{message,labelIds}]`, `labelsRemoved[...]`): Google says `messages` may miss changes, so an archive / Trash in Gmail could be lost (Orcanos Mail D109, 0.1.90). Skip label changes that are only UNREAD / IMPORTANT / CATEGORY_* — otherwise every email opened in Gmail is re-read (seen live: 405 conversations after one day). A thread that 404s on `threads.get` was deleted forever. |
| `users.messages.list` (Inbox check) | `GET /messages?q=in:inbox after:YYYY/MM/DD&maxResults=500` | Used by `sync.recheck_inbox` (R226, 0.1.92) and `sync.inbox_first` (R227) at every update: the set of threads really in the Inbox now. History can miss label-only changes (archive / Handled) and changes before a fixed bug, so saved threads marked INBOX but not in this list are read again with `threads.get` (404 = gone for good). 5 units / page. Fake adapter only; live pending. |

Body: walk `payload.parts` recursively; prefer `text/plain`, else strip `text/html`; base64**url** decode with padding.
**Quirk (seen live, Orcanos Mail D82):** Stripe-style invoices (e.g. Supabase) send a `text/plain` part that holds only the
subject; the real text (amount, *Visa ending in 4242*) is only in `text/html`. So prefer plain **unless it is a stub**: equal to
the subject, or under 300 chars while the HTML text is over 3× longer → use the HTML text. The `snippet` still has the opening
sentences (useful to repair saved stub bodies without a Gmail call).
Headers used: From, To, Cc, Reply-To, Subject, Message-ID, In-Reply-To, List-Unsubscribe, List-Id, Precedence, Auto-Submitted.
`after:`/`before:` take dates in the **account's** timezone at day granularity — re-filter by `internalDate` for exact windows.

## Write calls (only through guard.py after an approved batch)
Drafts are built (0.1.4, `LiveGmail` in `live.py`, verified against the fake adapter and a stubbed HTTP client; **live run
pending**). They need the drafts token + an approved batch, not the ALLOW switch (D31). Labels / Trash (built after 0.1.4, D37; stubbed-HTTP tests only, **live run pending**):
a third token, `gmail.modify` alone (`token_modify.json`, Settings → *Allow Gmail changes*, consent with
`access_type=offline`, no `include_granted_scopes`), used only for `batchModify` and `trash` through `guard.py`. These need an
approved batch **and** the ALLOW switch (typed once, stored in `settings` `live_writes` and kept through restarts until switched off, D40). Google's consent screen shows `gmail.modify` as "Read, compose, and send emails",
which is broader than the app uses. On an **Internal** consent screen no verification is needed. If Google refuses the scope,
add `gmail.modify` under the consent screen's *Data access* scopes. `batchModify` returns 204 with an empty body.
No automatic retry on a draft POST (a retry could leave two drafts); the actions layer checks `drafts.list` for an
unknown draft in the thread before a second attempt and reports "ambiguous" instead.

| Call | Request |
|---|---|
| `users.drafts.list` | `GET /drafts?maxResults=500&pageToken=` → `drafts[{id, message{id, threadId}}]`; filter by `threadId` client-side |
| `users.messages.batchModify` | `POST /messages/batchModify {ids, addLabelIds:[handled], removeLabelIds:["INBOX"]}` (≤1000 ids) |
| `users.messages.batchModify` (star) | Orcanos Mail D79: star = `{ids:[newest message], addLabelIds:["STARRED"]}`; unstar = `{ids:[every STARRED message], removeLabelIds:["STARRED"]}`. Same token / gates as labels. With a type (D80): `addLabelIds:["STARRED", "<TYPE>"]`, other type ids in `removeLabelIds`; unstar also removes the type ids it finds. Whether Gmail **accepts type ids** in batchModify is **not verified live**: the app retries once with STARRED only and keeps the type itself (`star_choices`). |
| `users.messages.trash` | `POST /messages/{id}/trash` (recoverable 30 days; never `delete`) |
| `users.messages.untrash` | `POST /messages/{id}/untrash` (no body; `gmail.modify`) — Undo of a trash (D78). Only removes TRASH as far as we rely on it: the app re-reads the thread and adds INBOX back itself if it is still missing. Fails after the 30 days. Fake + stub only, **not tried live** |
| `users.drafts.delete` | `DELETE /drafts/{id}` → **empty body** (don't `r.json()`); `gmail.compose` allows it — Undo of a saved draft (D78), only if the id is still in `drafts.list` for the thread (sent drafts leave the list). **Not tried live** |
| `users.drafts.create` | `POST /drafts {message:{threadId, raw}}` — raw = base64url RFC 2822 with `In-Reply-To` and `References` = parent Message-ID, `Subject: Re: <same>` |
| `users.drafts.update` | `PUT /drafts/{id} {id, message:{raw, threadId}}` — reuse the stored draft id (`draft_links`) to avoid duplicates; send `threadId` again or the draft can leave the thread |

**Raw body format (Orcanos Mail 0.1.96, R231):** `multipart/alternative` — `text/plain` (reply text, format marks removed) + `text/html` (`mailhtml.reply_html`); with attachments the whole thing sits in `multipart/mixed` (Python `EmailMessage.set_content` → `add_alternative(..., subtype='html')` → `add_attachment`). Built offline and checked in tests; not yet sent live.

`users.messages.send`: `POST /messages/send {raw, threadId}` → `{id, threadId, labelIds}`; 100 quota units. Same raw as a draft; Gmail
fills From. Never retry: 4xx or a connect error = not sent; a read timeout or 5xx = unknown, look in Sent. **Stubbed HTTP and the
fake adapter only; not verified live** (2026-11-30).

With attachments (forward, D74): `POST https://gmail.googleapis.com/upload/gmail/v1/users/me/messages/send?uploadType=multipart`,
`Content-Type: multipart/related; boundary=…`, part 1 JSON `{threadId}`, part 2 `message/rfc822` (raw bytes, not base64url). Same
answer, scope and no-retry rule. The app caps attachments at 18 MB (base64 adds a third; Gmail's email limit is 25 MB).
`users.messages.attachments.get` gives the bytes (`data` base64url); small parts carry `body.data` instead. `attachmentId`
changes on every read of the message: match files by `partId`. **Stubbed HTTP only, not verified live** (2026-11-30).

Raw message (`live.build_raw`): `email.message.EmailMessage` with To, Cc, Subject, In-Reply-To, References, plain-text body;
no From (Gmail fills it); `base64.urlsafe_b64encode(msg.as_bytes())`.
Extra recipients (0.1.15, R68): `actions.preview` takes `extra_to` / `extra_cc` — plain addresses only, de-duplicated,
never in both To and Cc, anything else → 400; they go into the same raw To / Cc headers (no extra Gmail call).
Tested with the fake adapter only, not yet on a live draft.

## Quotas — and what really happens (verified live 2026-11-28, zoharp@orcanos.com, ~358,800 messages)
Nominal: 250 quota units / user / second. Costs: messages.list 5, threads.get 10, messages.get 5, labels 1,
history 2, batchModify 50, trash 5, untrash 5, drafts.create 10, drafts.delete 10.

**Live finding:** sequential `threads.get?format=full` at full speed got **403 `rateLimitExceeded` ("User-rate limit
exceeded.") after ~50 calls**, well below the nominal limit, and the throttle then lasted over a minute. A 403
can be a rate limit, so check the reason in the error JSON (`error.errors[].reason`) before you treat it as a permission error.
What works (`live.py`): pace from the start (40 units/s ≈ 4 threads/s), **halve the rate on every refusal**
(min 5), creep up +25 % after 300 clean calls (max 120), honour `Retry-After` or "Retry after <ISO time>" in the
message, else wait 30 s × attempt. Log the reason, never the email. Make the scan resumable (skip stored thread ids).
Verified live: Desktop OAuth with an **Internal** consent screen and `gmail.readonly`, `getProfile`, `labels.list`
(resolves `0. Handled` → `Label_7`), `messages.list` with `after:/before:` query, `threads.get format=full`.

**Backfill an older window** (Orcanos Mail `refresh.scan_earlier`): `after:<since − 1 day> before:<current start + 1 day>`,
skip stored thread ids, and do **not** store `profile.historyId` afterwards (it would skip changes since the last history
sync). Move the stored start date only when no thread failed. Verified live 2026-11-29: 6 months, about 10,500 threads.

## See also
[google-sign-in.md](google-sign-in.md): app sign-in with the same Desktop client (identity only, `openid email`) and in-app **Connect Gmail** (`?gmail=1`: `gmail.readonly` offline token) ·
`orcanos-api` (other Orcanos integrations) · Google refs: users.threads, guides/threads, guides/drafts, users.history, guides/quotas.

## Star types in `labelIds` (verified in saved live mail, 2026-11-29)
A starred message has `STARRED` plus one type id. Compared with the Gmail screen: `RED_CIRCLE` = red `!`,
`PURPLE_CIRCLE` = purple `?`, `YELLOW_STAR` = the default star (Gmail drew it **blue**). `BLUE_CIRCLE` also seen
(blue `i`, inferred); other `<COLOUR>_CIRCLE` / `_STAR` inferred. `RED_BANG`, `PURPLE_QUESTION`… were never seen.
No extra call needed.
**Writing a type (verified live 2026-12-08):** `users.messages.modify` with `addLabelIds: ["STARRED", "RED_CIRCLE"]`
(`gmail.modify` token) is accepted; reading the message back shows both labels. Gmail's web screen may need a reload, and
shows only types in Settings → Stars *In use*.
