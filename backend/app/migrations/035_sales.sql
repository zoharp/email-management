-- 035: Sales finder (sales.py, R165, D84). For each conversation that looks like selling to a new customer: added to the
-- Sales topic (strong evidence), suggested on its Review card (some evidence), or "no" (the user said Not sales, or took it
-- out of the Sales topic). App state only, never Gmail. Keyed by the Gmail thread id, like topic_threads.
CREATE TABLE sales_marks (
  user_id          INTEGER NOT NULL REFERENCES users(id),
  gmail_thread_id  TEXT NOT NULL,
  status           TEXT NOT NULL CHECK (status IN ('added','suggested','no')),
  score            INTEGER NOT NULL DEFAULT 0,
  reasons          TEXT NOT NULL DEFAULT '[]',     -- JSON list of plain sentences: why it looks like sales
  by_user          INTEGER NOT NULL DEFAULT 0,     -- 1 = the user decided (Add to Sales / Not sales): the finder never changes it
  updated_at       TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  PRIMARY KEY (user_id, gmail_thread_id)
);
