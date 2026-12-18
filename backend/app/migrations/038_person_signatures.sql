-- 038: What a person's own email signature says (signatures.py, R180) + a running "what to know" summary per person
-- (person_brief.py). App state only, never Gmail.
CREATE TABLE person_signatures (
  person_id    INTEGER PRIMARY KEY REFERENCES people(id) ON DELETE CASCADE,
  title        TEXT,
  company      TEXT,
  phones       TEXT NOT NULL DEFAULT '[]',      -- JSON [{number, kind}] most seen first; kind = mobile / office / phone
  emails       TEXT NOT NULL DEFAULT '[]',      -- other addresses written in the signature
  website      TEXT,
  address      TEXT,
  linkedin     TEXT,
  sig_text     TEXT,                            -- the newest signature block, as written
  message_id   INTEGER,                         -- newest email read (cursor: later email = read again)
  found_ms     INTEGER,                         -- date of the email the newest signature came from
  updated_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

-- where the person's phone / role came from: 'sig' = their signature (kept up to date), 'user' = typed (never replaced)
ALTER TABLE people ADD COLUMN phone_src TEXT;
ALTER TABLE people ADD COLUMN role_src TEXT;
UPDATE people SET phone_src='user' WHERE phone IS NOT NULL AND trim(phone) != '';
UPDATE people SET role_src='user' WHERE role IS NOT NULL AND trim(role) != '';

CREATE TABLE person_briefs (
  person_id   INTEGER PRIMARY KEY REFERENCES people(id) ON DELETE CASCADE,
  brief_json  TEXT NOT NULL,
  engine      TEXT NOT NULL,
  covered     TEXT NOT NULL DEFAULT '{}',      -- JSON {thread id: latest_message_id it was written from}
  updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
