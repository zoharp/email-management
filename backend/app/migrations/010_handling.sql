-- 010: Handling. What the user decided for a conversation (priority, owners, work type) and the work types they teach
-- ("GE maintenance: P2, Nancy + Nikunj, topic GE, from gehealthcare.com"). A matching email later gets the type as a
-- suggestion in Review. App state only: nothing here ever changes Gmail.

CREATE TABLE work_types (
  id           INTEGER PRIMARY KEY,
  user_id      INTEGER NOT NULL REFERENCES users(id),
  name         TEXT NOT NULL,                 -- e.g. GE maintenance
  match_domain TEXT,                          -- sender domain (subdomains match too), e.g. gehealthcare.com
  match_words  TEXT NOT NULL DEFAULT '',      -- comma-separated; any one in subject or body (case-insensitive)
  priority     TEXT CHECK (priority IS NULL OR priority IN ('P1','P2','P3')),
  owners       TEXT NOT NULL DEFAULT '',      -- comma-separated names, e.g. Nancy, Nikunj
  topic_key    TEXT,                          -- learned topic to link the conversation to
  action       TEXT,                          -- suggested Review action (reply|follow|keep|latest|handled|trash)
  note         TEXT,
  uses         INTEGER NOT NULL DEFAULT 0,    -- times the user applied it
  enabled      INTEGER NOT NULL DEFAULT 1,
  updated_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, name)
);

CREATE TABLE thread_handling (
  user_id         INTEGER NOT NULL REFERENCES users(id),
  gmail_thread_id TEXT NOT NULL,
  priority        TEXT CHECK (priority IS NULL OR priority IN ('P1','P2','P3')),
  owners          TEXT NOT NULL DEFAULT '',
  work_type_id    INTEGER REFERENCES work_types(id) ON DELETE SET NULL,
  updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  PRIMARY KEY (user_id, gmail_thread_id)
);
