-- 025: Email groups. A named list of addresses, picked in a reply's To / Cc and replaced there by its addresses.
-- App state only: not a Gmail or Google group.
CREATE TABLE email_groups (
  id         INTEGER PRIMARY KEY,
  user_id    INTEGER NOT NULL REFERENCES users(id),
  name       TEXT NOT NULL COLLATE NOCASE,
  emails     TEXT NOT NULL,
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, name)
);
