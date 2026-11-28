# Database and teaching

## Storage model

Use Postgres as the source of truth for app state and Gmail as the source of truth for mailbox state. Scope all records to the user or workspace and, where applicable, the Gmail account. Use UTC timestamps and a timezone setting for date views.

| Entity | Fields and constraints |
|---|---|
| mailbox | account key, email, timezone, handled_label_id, token reference, history cursor, last sync |
| thread | mailbox_id + gmail_thread_id unique, subject, latest activity id/time, summary, last reviewed revision |
| message | mailbox_id + gmail_message_id unique, thread_id, internal date, direction, sender/recipients, labels, RFC Message-ID, optional sanitized text cache |
| review_run | id, scope, timezone, window start/end, start/end time, cursor, coverage, status |
| recommendation | run_id, thread_id, eligible message_id, thread revision, disposition, reason, priority, suggested reply, evidence IDs, rules version |
| task | id, thread_id, source message_id, title, next_action, priority, owner, due_at, waiting_on, status |
| person / organization | stable IDs, names, normalized email identities or aliases, roles, relationship, last verified |
| knowledge_item | stable key, kind, linked people/orgs, title, status, fact or decision, owner, due_at, confidence, last verified |
| knowledge_source | knowledge item ID, mailbox/thread/message IDs, observed date, short evidence note |
| rule / rule_version | match scope, conditions, intended recommendation, examples, priority, state, author, timestamp |
| feedback | recommendation, suggested action, selected action, note, one-time or recurring, rule proposal |
| draft_link | mailbox/thread/reply-parent, Gmail draft ID, content hash, observed revision |
| action_batch / action_item | exact approved targets and expected versions, idempotency key, previous and resulting labels, timestamps, actor, result, retry state |

Store message labels individually or in an indexed array. Use a task deduplication key when creating the same follow-up from a repeated review. Persist old knowledge values in an event or revision history. Retain proposal and confirmed decision as distinct states.

## Teach flow

1. Offer “Teach” beside an edited recommendation or reply. Ask what to change and the scope, such as this thread, this sender, this account, or a category. Default to this thread.
2. Show the proposed rule in plain English with match conditions, examples and a preview of how it affects already-reviewed mail.
3. Require user confirmation before enabling a recurring rule. Preserve prior versions and allow disable, rollback, and edit.
4. More specific confirmed rules win over broader rules. A manual selection wins for its current review. Action approval remains required. If two enabled rules conflict at equal priority, show both and ask the user.
5. Track accepted and overridden recommendations to suggest new rules. Leave suggested rules inactive until reviewed.

Example: “Move payment confirmations to Handled. Keep bills with a balance due in Inbox.” Test the rule on receipts, Auto Pay notices, payment failures, and manual bills before enabling.

## Markdown interchange

The DB drives runtime queries. Provide a documented, versioned Markdown export for portability and development LLM handoffs. Export `people.md`, `accounts.md`, `open-issues.md`, `decisions.md`, `recurring-issues.md`, and `rules.md`. Use stable IDs, labels, status, dates, owner, and Gmail evidence links. Read Markdown files through a strict schema on import, preview changes, and merge by stable ID. If a newer DB revision exists, show a conflict and let the user choose which revision to keep. Rule changes from imports require confirmation. Do not include raw email bodies, secrets, message attachments, or session links in default exports.

```yaml
schema_version: 1
records:
  - id: issue-impilo-support-account
    kind: open_issue
    account: Impilo
    title: Restore dedicated support access
    status: open
    owner: Prashant Shukla
    due_date: null
    observed_on: 2026-11-28
    source_thread_id: 1a21ed3071f561f1
    next_action: Confirm restoration and verify access before configuration.
```

## Starting lessons from November

- **Impilo** — Prashant coordinates restoration of the dedicated support account. Casey and Brittany are customer contacts. Confirm access before setup.
- **GE** — The permissions reports were delivered. Validation environment questions and webinar scheduling are distinct work items.
- **Nordic Nexus** — Track reply backlog, daily owner and 24-hour target. Store campaign performance separately from ownership.
- **Oxford Brain Diagnostics** — The original thread was acknowledged. Use the active scheduling thread with Rakesh and Frank for requirements discovery.
- **Wavestone** — Repeated form notifications can refer to one inquiry. Deduplicate by contact and opportunity, link the original messages, and keep the test submission separate.
- **Current Health and SeeAll** — Store specific document-review requirements and approved workarounds with the corresponding account and source.

On each review, resolve people by exact address or confirmed alias, retrieve records for the thread and account, and include only relevant, dated context in the LLM request. Ask for structured outputs with disposition, next action, evidence message IDs, priority and uncertainty. Validate enums and evidence server-side. Leave inferred person matches and business outcomes unconfirmed. When a later email settles an open issue, close or update the existing record and keep the earlier evidence.
