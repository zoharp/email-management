-- Text rules (R199): a sender rule can match words in the email text (subject + text), optionally only from one sender
-- (an email address or a domain). The CHECK on match_type cannot be altered, so the table is rebuilt under the same ids.
-- Nothing references sender_rules.
CREATE TABLE sender_rules_new (
  id         INTEGER PRIMARY KEY,
  user_id    INTEGER NOT NULL REFERENCES users(id),
  match_type TEXT NOT NULL CHECK (match_type IN ('email','domain','subject','text')),
  pattern    TEXT NOT NULL,             -- exact email, domain, or case-insensitive subject / text substring
  sender     TEXT NOT NULL DEFAULT '',  -- text rules only: '' = anyone, else an email address or a domain
  treatment  TEXT NOT NULL CHECK (treatment IN ('junk','keep','important','handled','trash')),
  note       TEXT,
  enabled    INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, match_type, pattern, sender)
);
INSERT INTO sender_rules_new(id, user_id, match_type, pattern, treatment, note, enabled, created_at)
  SELECT id, user_id, match_type, pattern, treatment, note, enabled, created_at FROM sender_rules;
DROP TABLE sender_rules;
ALTER TABLE sender_rules_new RENAME TO sender_rules;
