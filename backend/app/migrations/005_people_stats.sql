-- 0.1.4: People — category (contractor, supplier…), phone, editable emails/merge — and the cached people statistics.
-- App state only: nothing here ever changes Gmail.

ALTER TABLE people ADD COLUMN category TEXT;     -- NULL = taken from the company type (see crm.CATEGORIES)
ALTER TABLE people ADD COLUMN phone TEXT;
ALTER TABLE people ADD COLUMN updated_at TEXT;

-- Per-conversation statistics. A conversation is recomputed only when its Gmail revision or junk state changes
-- (sync deletes and re-inserts a changed thread's messages, so message ids are not a usable watermark).
CREATE TABLE stat_threads (
  thread_id   INTEGER PRIMARY KEY,           -- threads.id (stable across updates)
  mailbox_id  INTEGER NOT NULL,
  revision    TEXT,
  kept        INTEGER NOT NULL               -- 1 = counted (not junk)
);
CREATE INDEX ix_stat_threads_mb ON stat_threads(mailbox_id);

-- One row per conversation x person x month. Mail I send counts for every person on To / Cc.
CREATE TABLE stat_rows (
  mailbox_id  INTEGER NOT NULL,
  thread_id   INTEGER NOT NULL,
  person_id   INTEGER NOT NULL,
  month       TEXT NOT NULL,                 -- YYYY-MM in the user's time zone
  msgs_in     INTEGER NOT NULL DEFAULT 0,
  msgs_out    INTEGER NOT NULL DEFAULT 0,
  words_in    INTEGER NOT NULL DEFAULT 0,
  words_out   INTEGER NOT NULL DEFAULT 0,
  first_ms    INTEGER,
  last_ms     INTEGER,
  PRIMARY KEY (thread_id, person_id, month)
);
CREATE INDEX ix_stat_rows_mb ON stat_rows(mailbox_id, month);
CREATE INDEX ix_stat_rows_person ON stat_rows(person_id, month);

-- Each message once (totals, average length, weekday x hour), per conversation x month x weekday x hour.
CREATE TABLE stat_hours (
  mailbox_id  INTEGER NOT NULL,
  thread_id   INTEGER NOT NULL,
  month       TEXT NOT NULL,
  dow         INTEGER NOT NULL,              -- 0 = Monday
  hour        INTEGER NOT NULL,
  msgs_in     INTEGER NOT NULL DEFAULT 0,
  msgs_out    INTEGER NOT NULL DEFAULT 0,
  words_in    INTEGER NOT NULL DEFAULT 0,
  words_out   INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (thread_id, month, dow, hour)
);
CREATE INDEX ix_stat_hours_mb ON stat_hours(mailbox_id, month);

-- Finished dashboards (one per period), kept until the user refreshes.
CREATE TABLE stat_cache (
  user_id     INTEGER NOT NULL,
  key         TEXT NOT NULL,
  sig         TEXT NOT NULL,                 -- data revision | people edits revision | day
  computed_at TEXT NOT NULL,
  payload     TEXT NOT NULL,
  PRIMARY KEY (user_id, key)
);
