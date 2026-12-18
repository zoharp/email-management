-- Notes on a conversation (R219): the user's own short note on an email, shown on the Review card and the
-- conversation page. One per conversation; app state only, never written to Gmail and never sent to Claude.

CREATE TABLE IF NOT EXISTS thread_notes (
    user_id         INTEGER NOT NULL REFERENCES users(id),
    gmail_thread_id TEXT NOT NULL,
    note            TEXT NOT NULL,
    updated_at      TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, gmail_thread_id)
);
