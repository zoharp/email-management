-- 041 (0.1.69, R198, D94): drafts learn from your comments. App state only: nothing here ever changes Gmail.
-- Each AI draft remembers how it was asked (improve / polish), the comment that asked for it (a rewrite of parent_id),
-- and the text you finally sent or saved as a Gmail draft. Suggest changes reads the rows not yet coached.
ALTER TABLE draft_requests ADD COLUMN mode TEXT NOT NULL DEFAULT 'improve';
ALTER TABLE draft_requests ADD COLUMN parent_id INTEGER REFERENCES draft_requests(id);
ALTER TABLE draft_requests ADD COLUMN comment TEXT;            -- your comment on the parent's draft (this row = the rewrite)
ALTER TABLE draft_requests ADD COLUMN final_text TEXT;         -- what went out (sent) or into Gmail drafts
ALTER TABLE draft_requests ADD COLUMN final_how TEXT;          -- 'sent' | 'draft'
ALTER TABLE draft_requests ADD COLUMN final_at TEXT;
ALTER TABLE draft_requests ADD COLUMN coached_at TEXT;         -- read by Suggest changes

-- Changes to the writing guide (Playbook page 'guide') suggested by Claude from your comments and edits.
-- Nothing is applied until you accept it; the guide keeps every version (playbook_revisions).
CREATE TABLE guide_suggestions (
  id         INTEGER PRIMARY KEY,
  user_id    INTEGER NOT NULL REFERENCES users(id),
  kind       TEXT NOT NULL CHECK (kind IN ('add','change','remove')),
  old_text   TEXT NOT NULL DEFAULT '',           -- change / remove: the guide line as it was
  new_text   TEXT NOT NULL DEFAULT '',           -- add / change: the new line
  why        TEXT NOT NULL DEFAULT '',
  evidence   TEXT NOT NULL DEFAULT '[]',         -- draft_requests ids (JSON)
  status     TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','accepted','rejected')),
  engine     TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  decided_at TEXT
);
CREATE INDEX guide_suggestions_user ON guide_suggestions(user_id, status);
