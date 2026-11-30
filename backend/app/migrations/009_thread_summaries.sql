-- 009: Review card summaries — a short topic and a one-line description per conversation, written by Claude.
-- Cached per thread revision (a new message or label change makes a new summary). App state only, never Gmail.
CREATE TABLE thread_summaries (
  thread_id   INTEGER PRIMARY KEY REFERENCES threads(id),
  revision    TEXT,
  topic       TEXT NOT NULL,
  gist        TEXT NOT NULL,
  engine      TEXT NOT NULL,
  created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
