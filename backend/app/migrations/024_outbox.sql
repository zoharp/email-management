-- Send email (D69): one row per email the user was shown. Apart from action_batches on purpose: a batch can never send.
-- prepared, sending, sent, refused (certainly not sent), unknown (no answer: may be sent, never retried),
-- changed (conversation changed after the preview), expired
CREATE TABLE outbox (
  id               INTEGER PRIMARY KEY,
  mailbox_id       INTEGER NOT NULL REFERENCES mailboxes(id),
  thread_id        INTEGER NOT NULL REFERENCES threads(id),
  parent_id        TEXT NOT NULL,
  confirm_hash     TEXT NOT NULL UNIQUE,
  expected_revision TEXT NOT NULL,
  payload          TEXT NOT NULL,
  status           TEXT NOT NULL DEFAULT 'prepared'
                   CHECK (status IN ('prepared','sending','sent','refused','unknown','changed','expired')),
  detail           TEXT,
  gmail_message_id TEXT,
  actor            TEXT NOT NULL,
  created_ms       INTEGER NOT NULL,
  approved_at      TEXT,
  finished_at      TEXT
);
CREATE INDEX outbox_thread ON outbox(thread_id);
