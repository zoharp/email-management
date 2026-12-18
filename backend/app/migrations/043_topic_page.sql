-- Topic page like a company page (R201, D96).
-- 1. topics.instructions: what the user wants the AI to arrange for this topic, in their words (e.g. "When does the lease
--    end, who do I call, can I change the car, what does it cost"). Trusted, like a card; the brief answers each line.
-- 2. Key facts & links on a topic too: key_facts gets topic_id. The CHECK (exactly one owner) cannot be altered, so the
--    table is rebuilt under the same ids. Nothing references key_facts.
ALTER TABLE topics ADD COLUMN instructions TEXT;

CREATE TABLE key_facts_new (
    id         INTEGER PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    person_id  INTEGER REFERENCES people(id) ON DELETE CASCADE,
    org_id     INTEGER REFERENCES organizations(id) ON DELETE CASCADE,
    topic_id   INTEGER REFERENCES topics(id) ON DELETE CASCADE,
    text       TEXT NOT NULL,
    url        TEXT,
    pos        INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    CHECK ((person_id IS NOT NULL) + (org_id IS NOT NULL) + (topic_id IS NOT NULL) = 1)
);
INSERT INTO key_facts_new (id, user_id, person_id, org_id, text, url, pos, created_at, updated_at)
    SELECT id, user_id, person_id, org_id, text, url, pos, created_at, updated_at FROM key_facts;
DROP TABLE key_facts;
ALTER TABLE key_facts_new RENAME TO key_facts;
CREATE INDEX IF NOT EXISTS key_facts_person ON key_facts(person_id);
CREATE INDEX IF NOT EXISTS key_facts_org ON key_facts(org_id);
CREATE INDEX IF NOT EXISTS key_facts_topic ON key_facts(topic_id);
