-- 0.1.4: Teach from sources. A taught term gets sources (local files / folders, web pages) and a knowledge page that
-- Claude writes from your notes + those sources + recent mail. App state only: nothing here ever changes Gmail.

CREATE TABLE teaching_sources (
  id          INTEGER PRIMARY KEY,
  teaching_id INTEGER NOT NULL REFERENCES teachings(id) ON DELETE CASCADE,
  kind        TEXT NOT NULL CHECK (kind IN ('file','url')),
  location    TEXT NOT NULL,                 -- absolute file path, or http(s) URL
  title       TEXT,
  text        TEXT NOT NULL DEFAULT '',      -- extracted plain text (capped)
  chars       INTEGER NOT NULL DEFAULT 0,
  error       TEXT,                          -- why it could not be read, if so
  fetched_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (teaching_id, kind, location)
);

ALTER TABLE teachings ADD COLUMN page_md TEXT;
ALTER TABLE teachings ADD COLUMN page_sources TEXT;          -- JSON [{n, kind, location, title, gmail_thread_id}]
ALTER TABLE teachings ADD COLUMN page_engine TEXT;
ALTER TABLE teachings ADD COLUMN page_at TEXT;
ALTER TABLE teachings ADD COLUMN page_version INTEGER NOT NULL DEFAULT 0;

CREATE TABLE teaching_page_revisions (
  teaching_id INTEGER NOT NULL REFERENCES teachings(id) ON DELETE CASCADE,
  version     INTEGER NOT NULL,
  page_md     TEXT NOT NULL,
  page_at     TEXT,
  PRIMARY KEY (teaching_id, version)
);
