-- 0.1.3: Teach AI. What the user tells the AI directly (e.g. "Ask Paul is ..."). Written by the user, so it is
-- trusted background for every Claude prompt. App state only: nothing here ever changes Gmail.

CREATE TABLE teachings (
  id              INTEGER PRIMARY KEY,
  user_id         INTEGER NOT NULL REFERENCES users(id),
  key             TEXT NOT NULL,              -- slug of the term
  term            TEXT NOT NULL,              -- e.g. Ask Paul
  aliases         TEXT NOT NULL DEFAULT '',   -- comma-separated other names, e.g. AskPaul, Paul bot
  body_md         TEXT NOT NULL,              -- what the AI should know, in the user's words
  gmail_thread_id TEXT,                       -- the conversation it was taught from, if any
  version         INTEGER NOT NULL DEFAULT 1,
  updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, key)
);

CREATE TABLE teaching_revisions (
  teaching_id INTEGER NOT NULL REFERENCES teachings(id) ON DELETE CASCADE,
  version     INTEGER NOT NULL,
  body_md     TEXT NOT NULL,
  changed_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  PRIMARY KEY (teaching_id, version)
);
