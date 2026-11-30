-- 006 (0.1.4): "How I write" lessons. kind='term' (what something is, matched by name in the text) or kind='writing'
-- (how the user writes replies; added to every AI draft). App state only: nothing here ever changes Gmail.
ALTER TABLE teachings ADD COLUMN kind TEXT NOT NULL DEFAULT 'term';

-- Every AI draft request: what the user asked for and what the AI wrote (the user edits it before saving to Gmail).
CREATE TABLE draft_requests (
  id              INTEGER PRIMARY KEY,
  user_id         INTEGER NOT NULL REFERENCES users(id),
  gmail_thread_id TEXT NOT NULL,
  reply_all       INTEGER NOT NULL DEFAULT 0,
  instruction     TEXT NOT NULL,
  draft_text      TEXT NOT NULL,
  engine          TEXT NOT NULL,              -- model id, or 'template' without an API key
  created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
