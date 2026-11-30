-- 018: Company types the user adds ("Distributor", "Reseller", "Consultant"). Each one works like a built-in type
-- (base_kind) so junk, VIP, priority and insights rules keep working: a company with a custom type has
-- organizations.kind = base_kind and organizations.type_id = the custom type.

CREATE TABLE org_types (
  id         INTEGER PRIMARY KEY,
  user_id    INTEGER NOT NULL REFERENCES users(id),
  label      TEXT NOT NULL,
  base_kind  TEXT NOT NULL DEFAULT 'partner'
             CHECK (base_kind IN ('customer','prospect','lead','vendor','partner','former','internal','newsletter','unknown')),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, label)
);

ALTER TABLE organizations ADD COLUMN type_id INTEGER REFERENCES org_types(id) ON DELETE SET NULL;
