-- 0.1.3 (part 2): topics can take a conversation out, have a category, and keep AI wizard runs.
-- App state only: nothing here ever changes Gmail.

ALTER TABLE topic_threads ADD COLUMN excluded INTEGER NOT NULL DEFAULT 0;  -- 1 = matched by words, taken out by the user

-- Topic category (e.g. Business opportunity), so topics can be listed by kind.
ALTER TABLE topics ADD COLUMN category TEXT;

-- AI wizard: prompts the user picks from and edits; each run is kept on the topic.
CREATE TABLE ai_prompts (
  id          INTEGER PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES users(id),
  key         TEXT NOT NULL,
  title       TEXT NOT NULL,
  category    TEXT,                     -- the topic category this prompt is meant for (a hint, not a limit)
  body        TEXT NOT NULL,
  web         INTEGER NOT NULL DEFAULT 0,  -- 1 = Claude may search the public web (e.g. the approacher's portfolio)
  version     INTEGER NOT NULL DEFAULT 1,
  updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, key)
);

CREATE TABLE topic_analyses (
  id          INTEGER PRIMARY KEY,
  topic_id    INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
  prompt_key  TEXT,
  prompt_title TEXT NOT NULL,
  prompt_body TEXT NOT NULL,            -- the exact prompt used, as edited for this run
  web         INTEGER NOT NULL DEFAULT 0,
  result_md   TEXT NOT NULL,
  sources     TEXT NOT NULL DEFAULT '[]',  -- [{n, gmail_thread_id, subject, date}] so [n] links open the email
  engine      TEXT,
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
