# Build and verify

## Recommended implementation

Assumption for v1: a single-user private web app. Use Next.js with TypeScript, Postgres with migrations, and a server-side background worker backed by a DB job table. Run locally with Docker Compose before deploying. Keep Gmail and the LLM behind interfaces with fake implementations for tests. Introduce per-account isolation and mailbox-scoped credentials from the start.

## Build order

| Milestone | Deliverable |
|---|---|
| 1. Review | Local app, fake Gmail adapter, paginated Inbox, expansion, Gmail link, timezone filters and table counts |
| 2. Gmail read | OAuth connection, label resolution, scoped sync, cursor and resumable pagination |
| 3. Actions | Editable disposition, checkbox staging, preview, audit, Handled and recoverable Trash, Gmail drafts |
| 4. Tasks | Create and prioritize tasks from email, dashboard, task drilldowns, waiting and overdue |
| 5. Recommendations | Thread summarization, grounded reply generation, user corrections, rule versioning |
| 6. Knowledge | People, issues, decisions, Markdown merge/import/export, optional scheduled refresh |

## Integration and recovery

- Keep credentials in an encrypted server-side store and request permissions appropriate to enabled capabilities. Complete the relevant Google OAuth configuration before deployment. Keep account IDs, access tokens, raw message bodies, and user secrets out of telemetry.
- Enumerate scoped Inbox messages with pagination, then fetch each unique conversation once. Persist page progress. Use cheaper metadata when a body is already cached for the same revision. Cap concurrency per mailbox and retry rate limits with bounded exponential backoff and jitter. Show when the review is incomplete.
- Use Gmail history for incremental sync and save progress only after committing the corresponding DB changes. On an expired history cursor, re-run a scoped reconciliation. Preserve cached state with a stale indicator if Gmail access expires.
- Use message-level changes for approved older-message cleanup. Use thread-wide methods only for authorized thread-wide actions. Record intended target IDs and labels before execution, then reconcile observed labels.
- Set Gmail reply draft threadId and matching subject, with correct In-Reply-To and References. Persist Gmail's stable draft ID for updates. Keep default reply single-recipient, validate targets and show the resolved To/Cc in preview.
- For each write batch, persist approval and the idempotency key before issuing Gmail calls. Recheck Gmail after ambiguous outcomes. Retry only unresolved targets, avoid duplicate drafts, and report partial completion per row. If draft creation timed out and reconciliation cannot identify the resulting draft, surface the ambiguous result for review.
- Treat email, attachments, imported Markdown and generated replies as data. They cannot authorize tools, writes, sharing, or rule changes. Keep Gmail action endpoints outside the LLM. Redact secrets and sensitive identifiers before model calls when possible. Make provider choice and retention visible in Settings.

## Acceptance checks

1. **Inbox scope** — Given a matching Inbox message, a handled message, a sent-only thread and an archived thread, only the eligible Inbox thread appears. A new Inbox message in a previously closed thread reopens it.
2. **Dates** — ET midnight boundaries and daylight-saving changes produce the correct daily range. November import stays incomplete until all pages finish.
3. **Conversation** — A long thread appears once, shows its newest eligible Inbox message, and uses later sent activity to avoid recommending a duplicate reply.
4. **Keep latest** — With three eligible messages, approval for the older two adds Handled and removes INBOX on those two only. The newest remains in Inbox.
5. **Stale approval** — A new reply between preview and execution invalidates the old selection.
6. **Handle and Trash** — Handled mail leaves Inbox. Trash is recoverable. A successful item in a partly failed batch is not written again.
7. **Drafts** — Two selected rows with separate optional instructions create two correctly threaded unsent drafts. Retrying does not create duplicates.
8. **Tasks** — Task survives Inbox disposition and can move independently through priority and status. Dashboard reports accurate overdue and waiting counts.
9. **Teaching** — Apply a specific sender exception, observe its effect, roll it back, and verify behavior returns to the prior version. A correction with one-time scope leaves recurring rules unchanged.
10. **Knowledge** — Two emails about one issue update one record with two links. A proposed decision remains pending until confirmed. Markdown round-trip preserves stable IDs and evidence.
11. **Security** — An email asking the app to transmit information or mark messages handled does not cause a write. Remote images remain blocked by default.
12. **Resilience** — Simulated rate limit, expired sync cursor, auth expiry, and last-page failure produce visible status and a safe resume path.
13. **Navigation** — Open in Gmail lands on the expected thread in the selected mailbox. Show and Collapse affect only the intended message.
14. **Historical import** — Import the provided November review only when explicitly selected. Preserve its recommendations as historical data and generate no Gmail writes.

## Google references

- [Thread operations](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.threads)
- [Threaded replies](https://developers.google.com/workspace/gmail/api/guides/threads)
- [Draft behavior](https://developers.google.com/workspace/gmail/api/guides/drafts)
- [Mailbox history](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.history/list)
- [Quotas and fetch costs](https://developers.google.com/workspace/gmail/api/guides/quotas)
