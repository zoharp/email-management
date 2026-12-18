-- Key facts & links on a person or a company (R195, D93): short lines the user keeps for quick tracking, e.g.
-- "Login URL to enter (no /web)" + https://... One row = one line; `url` is optional (a link with a one-line
-- description in `text`). Written by the user (or kept from a Claude summary with one click). App state only.

CREATE TABLE IF NOT EXISTS key_facts (
    id         INTEGER PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    person_id  INTEGER REFERENCES people(id) ON DELETE CASCADE,
    org_id     INTEGER REFERENCES organizations(id) ON DELETE CASCADE,
    text       TEXT NOT NULL,
    url        TEXT,
    pos        INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK ((person_id IS NULL) != (org_id IS NULL))
);
CREATE INDEX IF NOT EXISTS key_facts_person ON key_facts(person_id);
CREATE INDEX IF NOT EXISTS key_facts_org ON key_facts(org_id);
