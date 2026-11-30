-- 0.1.3 (part 1, already applied on the live DB; never edit): what the user did with an insight (remove / comment), and threads pinned to a learned topic.
-- App state only: nothing here ever changes Gmail.

CREATE TABLE insight_marks (
  id              INTEGER PRIMARY KEY,
  user_id         INTEGER NOT NULL REFERENCES users(id),
  kind            TEXT NOT NULL,          -- overlooked | waiting | long
  gmail_thread_id TEXT NOT NULL,
  status          TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','removed')),
  note            TEXT,
  updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, kind, gmail_thread_id)
);

CREATE TABLE topic_threads (
  topic_id        INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
  gmail_thread_id TEXT NOT NULL,
  added_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  PRIMARY KEY (topic_id, gmail_thread_id)
);
