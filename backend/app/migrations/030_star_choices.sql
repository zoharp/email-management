-- Star types (R147, D80): the type the user picked, kept by the app when Gmail does not take the type label
-- (Gmail then shows a plain star). A type Gmail does show always wins (analysis.star_map).
CREATE TABLE star_choices (
  mailbox_id      INTEGER NOT NULL REFERENCES mailboxes(id),
  gmail_thread_id TEXT NOT NULL,
  star_type       TEXT NOT NULL,
  updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  PRIMARY KEY (mailbox_id, gmail_thread_id)
);
