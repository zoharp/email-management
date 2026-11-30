-- 016: People profiles. A LinkedIn link per person (typed by the user or found in their email signature) and a
-- short profile written by Claude from the web (public search results, incl. LinkedIn when public) plus our mail.
-- App state only: nothing here changes Gmail, and the app never logs in to or scrapes LinkedIn.

ALTER TABLE people ADD COLUMN linkedin_url TEXT;
ALTER TABLE people ADD COLUMN linkedin_src TEXT;   -- 'user' = typed by hand (kept), 'mail' = found in their signature, 'web' = found by a profile run

CREATE TABLE person_profiles (
  id          INTEGER PRIMARY KEY,
  person_id   INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
  result_md   TEXT NOT NULL,                 -- Markdown, web claims carry their link
  model       TEXT,
  web_searches INTEGER NOT NULL DEFAULT 0,
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE INDEX ix_person_profiles_person ON person_profiles(person_id, id);
