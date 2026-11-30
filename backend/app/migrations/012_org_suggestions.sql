-- 012: Suggested company types (customer, prospect, supplier...). The app suggests a type from the mail (rules, or
-- Claude when the user asks); the user accepts, changes or dismisses it. App state only: nothing here changes Gmail.

CREATE TABLE org_suggestions (
  org_id      INTEGER PRIMARY KEY REFERENCES organizations(id) ON DELETE CASCADE,
  kind        TEXT NOT NULL,                 -- one of the organization kinds
  reason      TEXT,                          -- why, in plain words
  source      TEXT NOT NULL CHECK (source IN ('rules','ai')),
  dismissed   INTEGER NOT NULL DEFAULT 0,    -- 1 = the user said no; not suggested again from the same source
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
