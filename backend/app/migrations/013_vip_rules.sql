-- 013: Automatic VIP. The user writes rules ("everyone at customer companies", "everyone at GE", "anyone whose role
-- says CEO", "people I write to often"); the app suggests more. People the user marked by hand keep their mark.
-- App state only: nothing here changes Gmail.

CREATE TABLE vip_rules (
  id          INTEGER PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES users(id),
  match_type  TEXT NOT NULL CHECK (match_type IN ('org_kind','org','domain','role','writes_often')),
  value       TEXT NOT NULL,                 -- company type / company id / domain / role words (comma-separated) / min emails
  note        TEXT,
  enabled     INTEGER NOT NULL DEFAULT 1,
  dismissed   INTEGER NOT NULL DEFAULT 0,    -- 1 = an app suggestion the user said no to (not suggested again)
  source      TEXT NOT NULL DEFAULT 'user' CHECK (source IN ('user','app')),
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, match_type, value)
);

ALTER TABLE people ADD COLUMN vip_set TEXT;     -- 'user' = importance set by hand, rules leave it; NULL = the VIP rules decide
ALTER TABLE people ADD COLUMN vip_reason TEXT;  -- why the rules made this person VIP

UPDATE people SET vip_set='user' WHERE importance!='normal';
