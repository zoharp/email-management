-- Data sources (R214, D102): web links the user keeps as a library, with a name and a description, to find again and
-- put into an email. `description` = the user's words; `ai_description` = Claude's search description (on click / after
-- saving, never from the page itself: the app does not open the link). `context` = the line around the link in the email
-- it was saved from (plain), `found_gid` / `found_subject` = that conversation. `url_key` = the address lower-cased
-- without a closing "/", one row per address. App state only.

CREATE TABLE IF NOT EXISTS data_sources (
    id             INTEGER PRIMARY KEY,
    user_id        INTEGER NOT NULL REFERENCES users(id),
    url            TEXT NOT NULL,
    url_key        TEXT NOT NULL,
    name           TEXT NOT NULL,
    description    TEXT NOT NULL DEFAULT '',
    ai_description TEXT,
    ai_keywords    TEXT,
    context        TEXT,
    found_gid      TEXT,
    found_subject  TEXT,
    used_count     INTEGER NOT NULL DEFAULT 0,
    last_used_at   TEXT,
    created_at     TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at     TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (user_id, url_key)
);

-- Each time a data source is put into an email of a conversation.
CREATE TABLE IF NOT EXISTS data_source_uses (
    id              INTEGER PRIMARY KEY,
    source_id       INTEGER NOT NULL REFERENCES data_sources(id) ON DELETE CASCADE,
    gmail_thread_id TEXT,
    used_at         TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS data_source_uses_source ON data_source_uses(source_id);
CREATE INDEX IF NOT EXISTS data_source_uses_thread ON data_source_uses(gmail_thread_id);
