-- 017: My assistant. Standing instructions the user writes ("a customer asked me something and nobody answered in 2
-- days: make me a P1 task"). After every scan the assistant follows them: plain rules when the sentence is clear, Claude
-- (with a daily spending cap) when it is not. It acts alone on app state (tasks, priority, owner, VIP, company type);
-- Gmail actions are only suggested on the Review card for the user to approve. Every action is logged with an undo.

CREATE TABLE assistant_instructions (
  id          INTEGER PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES users(id),
  text        TEXT NOT NULL,
  engine      TEXT NOT NULL DEFAULT 'auto' CHECK (engine IN ('auto','rules','ai')),   -- auto = rules if understood, else Claude
  plan        TEXT,                          -- JSON: what the plain rules understood {when: {...}, do: [...], clear: bool}
  enabled     INTEGER NOT NULL DEFAULT 1,
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE TABLE assistant_actions (
  id              INTEGER PRIMARY KEY,
  user_id         INTEGER NOT NULL REFERENCES users(id),
  instruction_id  INTEGER REFERENCES assistant_instructions(id) ON DELETE SET NULL,
  instruction     TEXT,                      -- the instruction's text at the time (kept if it is edited or deleted)
  thread_id       INTEGER REFERENCES threads(id) ON DELETE CASCADE,
  kind            TEXT NOT NULL CHECK (kind IN ('task','handle','vip','company_type','review')),
  value           TEXT,                      -- P1 / owner / customer / handled ...
  target_id       INTEGER,                   -- task id / person id / organization id
  before          TEXT,                      -- JSON: what it was, for Undo
  reason          TEXT,
  engine          TEXT NOT NULL CHECK (engine IN ('rules','ai')),
  status          TEXT NOT NULL DEFAULT 'done' CHECK (status IN ('done','undone','proposed','dismissed')),
  dedup           TEXT NOT NULL,             -- one action per instruction + kind + target: an undo is never redone
  created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, dedup)
);
CREATE INDEX ix_assistant_actions_thread ON assistant_actions(thread_id, status);

CREATE TABLE assistant_ai_seen (                -- Claude already read this conversation (this revision) for this instruction
  instruction_id  INTEGER NOT NULL REFERENCES assistant_instructions(id) ON DELETE CASCADE,
  thread_id       INTEGER NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
  revision        TEXT,
  PRIMARY KEY (instruction_id, thread_id)
);

CREATE TABLE assistant_runs (
  id           INTEGER PRIMARY KEY,
  user_id      INTEGER NOT NULL REFERENCES users(id),
  started_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  trigger      TEXT,
  threads      INTEGER NOT NULL DEFAULT 0,
  actions      INTEGER NOT NULL DEFAULT 0,
  ai_calls     INTEGER NOT NULL DEFAULT 0,
  cost_usd     REAL NOT NULL DEFAULT 0,
  note         TEXT
);
