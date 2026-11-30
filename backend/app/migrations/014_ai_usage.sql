-- 014: Claude usage and cost. One row per Claude API call the app makes (summaries, briefs, drafts, wizard, ...).
-- The cost is worked out when the call returns and kept on the row, so old rows never change when prices change.
-- App state only: nothing here touches Gmail.

CREATE TABLE ai_usage (
  id             INTEGER PRIMARY KEY,
  user_id        INTEGER REFERENCES users(id),
  at             TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  source         TEXT NOT NULL,              -- which feature made the call: summaries, topic_brief, draft, wizard, ...
  detail         TEXT,                       -- what it was about (topic title, number of conversations); never email text
  model          TEXT NOT NULL,              -- the model that answered (a fallback model when Claude switched)
  input_tokens   INTEGER NOT NULL DEFAULT 0,
  output_tokens  INTEGER NOT NULL DEFAULT 0,
  cache_read     INTEGER NOT NULL DEFAULT 0,
  cache_write    INTEGER NOT NULL DEFAULT 0,
  web_searches   INTEGER NOT NULL DEFAULT 0,
  cost_usd       REAL NOT NULL DEFAULT 0
);
CREATE INDEX ai_usage_user_at ON ai_usage(user_id, at);
