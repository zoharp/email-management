-- 011: Reminders ("Coming up"). Dates that matter, found in kept mail (delivery, meeting, deadline, payment, renewal,
-- travel) or added by the user. App state only: nothing here ever changes Gmail or the calendar.

CREATE TABLE reminders (
  id                INTEGER PRIMARY KEY,
  user_id           INTEGER NOT NULL REFERENCES users(id),
  thread_id         INTEGER REFERENCES threads(id),
  gmail_thread_id   TEXT,
  source_message_id TEXT,                    -- Gmail message id the date was read from (found ones)
  kind              TEXT NOT NULL DEFAULT 'other'
                    CHECK (kind IN ('delivery','meeting','deadline','payment','renewal','travel','other')),
  title             TEXT NOT NULL,
  start_date        TEXT NOT NULL,           -- YYYY-MM-DD in the user's timezone
  end_date          TEXT,                    -- a window (delivery Dec 4-8); NULL = one day
  at_time           TEXT,                    -- e.g. 2:00 PM
  note              TEXT,                    -- the words around the date, or the user's note
  from_domain       TEXT,
  source            TEXT NOT NULL CHECK (source IN ('found','manual')),
  status            TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','done','dismissed','replaced')),
  task_id           INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
  dedup_key         TEXT,
  created_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  updated_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, dedup_key)
);
CREATE INDEX ix_reminders_date ON reminders(user_id, status, start_date);
CREATE INDEX ix_reminders_thread ON reminders(thread_id);

-- "Don't find these from walmart.com": a sender domain + kind the finder skips
CREATE TABLE reminder_skips (
  user_id   INTEGER NOT NULL REFERENCES users(id),
  domain    TEXT NOT NULL,
  kind      TEXT NOT NULL,
  PRIMARY KEY (user_id, domain, kind)
);
