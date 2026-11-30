-- 022: Company name, website and logo, read from the company's own website (D56). App state only, never Gmail.
-- website_src = 'user': typed by the user, never replaced by a lookup.
CREATE TABLE org_sites (
  org_id       INTEGER PRIMARY KEY REFERENCES organizations(id) ON DELETE CASCADE,
  name         TEXT,
  website      TEXT,
  website_src  TEXT,
  logo         BLOB,
  logo_type    TEXT,
  error        TEXT,
  checked_at   TEXT
);
