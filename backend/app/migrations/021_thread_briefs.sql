-- 021: Conversation briefs (status + summary of a whole conversation, incl. what was quoted / forwarded inside it).
-- App state only, never Gmail.

-- The quoted / forwarded part of an email, cut from messages.body_text. Keyed by the Gmail id because a re-sync deletes
-- and re-inserts messages. A row with empty text = checked, nothing quoted. No row = saved before this existed.
CREATE TABLE message_quotes (
  mailbox_id        INTEGER NOT NULL REFERENCES mailboxes(id),
  gmail_message_id  TEXT NOT NULL,
  quoted_text       TEXT NOT NULL,
  PRIMARY KEY (mailbox_id, gmail_message_id)
);

CREATE TABLE thread_briefs (
  thread_id   INTEGER PRIMARY KEY REFERENCES threads(id),
  brief_json  TEXT NOT NULL,
  engine      TEXT NOT NULL,
  updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

-- Which emails a brief already covers: m:<gmail id> or q:<hash of the text>. Covered = never sent to Claude again.
CREATE TABLE thread_brief_parts (
  thread_id  INTEGER NOT NULL REFERENCES threads(id),
  part_key   TEXT NOT NULL,
  PRIMARY KEY (thread_id, part_key)
);
CREATE INDEX ix_brief_parts_key ON thread_brief_parts(part_key);

-- Earlier conversations (already summarised) that are quoted inside this one.
CREATE TABLE thread_brief_links (
  thread_id   INTEGER NOT NULL REFERENCES threads(id),
  related_id  INTEGER NOT NULL REFERENCES threads(id),
  PRIMARY KEY (thread_id, related_id)
);

-- Card summaries: written again only for a new email, not for a label change (revision covers both).
ALTER TABLE thread_summaries ADD COLUMN latest_message_id TEXT;
UPDATE thread_summaries SET latest_message_id = (SELECT t.latest_message_id FROM threads t WHERE t.id = thread_id
  AND t.revision = thread_summaries.revision);
