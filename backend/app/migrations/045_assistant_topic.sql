-- A rule can add the conversation to a topic (＋ Rule on a Review card, R209): a new assistant action kind 'topic'
-- (value = topic title, target_id = topic id). The CHECK on assistant_actions.kind cannot be altered, so the table is
-- rebuilt under the same ids. Nothing references assistant_actions.
CREATE TABLE assistant_actions_new (
  id              INTEGER PRIMARY KEY,
  user_id         INTEGER NOT NULL REFERENCES users(id),
  instruction_id  INTEGER REFERENCES assistant_instructions(id) ON DELETE SET NULL,
  instruction     TEXT,
  thread_id       INTEGER REFERENCES threads(id) ON DELETE CASCADE,
  kind            TEXT NOT NULL CHECK (kind IN ('task','handle','vip','company_type','review','topic')),
  value           TEXT,
  target_id       INTEGER,                   -- task id / person id / organization id / topic id
  before          TEXT,
  reason          TEXT,
  engine          TEXT NOT NULL CHECK (engine IN ('rules','ai')),
  status          TEXT NOT NULL DEFAULT 'done' CHECK (status IN ('done','undone','proposed','dismissed')),
  dedup           TEXT NOT NULL,
  created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, dedup)
);
INSERT INTO assistant_actions_new (id, user_id, instruction_id, instruction, thread_id, kind, value, target_id, before, reason,
  engine, status, dedup, created_at)
  SELECT id, user_id, instruction_id, instruction, thread_id, kind, value, target_id, before, reason,
  engine, status, dedup, created_at FROM assistant_actions;
DROP TABLE assistant_actions;
ALTER TABLE assistant_actions_new RENAME TO assistant_actions;
CREATE INDEX ix_assistant_actions_thread ON assistant_actions(thread_id, status);
