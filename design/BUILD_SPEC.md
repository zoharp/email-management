# Product behavior

## Core workflow

1. Connect Gmail and resolve the account-specific ID for `0. Handled`. Show the connected address, timezone and last successful sync.
2. Review Today uses the current local day in America/New_York. Support a custom date range and an explicit All Inbox backlog view. Historical dates filter email timestamps, not when the app syncs them.
3. Select only messages currently labeled INBOX within the window and exclude messages carrying the resolved Handled label. Group by Gmail thread ID. Display the newest eligible Inbox message, the latest conversation activity if different, and one summary with the decision, unanswered request and next step. Read earlier sent and received messages as context. Ignore unsent drafts when deciding latest activity.
4. For older Inbox messages in the same review window, suggest moving them to Handled while keeping the newest eligible message. Include exact message targets in the approval preview. A new eligible inbound message reopens a previously handled conversation. A previous label on another message does not suppress new Inbox mail.
5. Suggest one primary disposition per thread. Allow the user to change it, select rows individually or in bulk by action, and review a final action preview before execution.
6. Re-sync changed messages after execution and show success, failure, or skipped because the thread changed. Keep a completed action history.

## Review screen

- Cards in a compact list, no decorative badges or icons. Show subject, latest Inbox sender/date, unread status, short summary, current owner or dependency if known, and recommended action with reason.
- Show expands the full latest eligible message. Collapse hides it. An optional thread-history view opens earlier messages. Block remote images by default and render sanitized content. Verify Open in Gmail using the correct mailbox and thread.
- Filters include action, date, priority, account, task status, and keyword. Show due and high-priority items first.
- Each row has an action selector and checkbox. Selecting Draft Reply reveals an optional instructions textbox. The user can regenerate a suggested reply, edit it, and compare it to the source request. Bulk Draft Replies saves unsent Gmail drafts for selected rows once approved.
- Task creation is independent of email disposition. Show which task is linked before archiving the source email.
- If the app needs an answer, ask one short question with two or three meaningful options and an optional free-text answer. Example: “Who should own Nordic replies? Alisa, Zohar, or decide later.” Capture the answer as a one-time decision unless the user chooses to make it a rule.

## Action semantics

| Action | App behavior |
|---|---|
| Move to `0. Handled` | Add resolved label and remove INBOX on the approved message IDs. An explicit whole-thread selection must show which messages it affects. |
| Keep latest / handle earlier | Apply Handled and remove INBOX only from approved older eligible messages. Leave the newest eligible message in Inbox. |
| Trash | Use recoverable Gmail Trash for the approved target. Default to the selected message. Offer whole-thread Trash explicitly with a message count. |
| Draft reply | Preview editable text and recipient, then create or update an unsent Gmail draft. The user sends it from Gmail in v1. |
| Keep in Inbox | Record the user's disposition. No Gmail label change. Optionally set a revisit date. |
| Follow up | Offer a linked task with a specific action, priority and assignee. An email response can be drafted separately. |
| Mark as task | Save an independently managed task so it remains open after the email is handled. |

Before writes, check the current account, current labels, expected latest eligible message, reply parent, and target IDs. If a newer relevant message arrives or the target changes, refresh the recommendation and request approval for the updated selection. Reply targets the intended correspondent and uses Reply-To where applicable. Show recipients and let the user choose reply or reply all.

## Dashboard

- Today and backlog counts by disposition, plus replies awaiting review, tasks due today, overdue tasks, and tasks waiting on others.
- Drill directly into filtered review rows or tasks from each count.
- Show account, source Gmail link, owner, due date, latest update and next action on tasks.
- Task priorities P1 urgent, P2 important, P3 routine. States Open, Waiting, Done and Canceled. Include manual override, due date, waiting-on field, and optional notes.
- Use calendar days in the configured timezone and count distinct threads or tasks consistently. Mark paused sync or stale data visibly.

## Settings

- Editable timezone, Handled label, date defaults, priorities, reply tone, sender rules, LLM provider settings, and data retention.
- Add Teach, Knowledge, and Activity views. Support manual review by default. Optional scheduled refresh is off until explicitly enabled. A scheduled run can sync and recommend, with the same approval boundary for Gmail writes.
