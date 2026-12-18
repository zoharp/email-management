-- R229: conversations an update already read, so a stopped update goes on where it stopped instead of from the start.
-- Rows belong to the run that started from `from_cursor`; cleared when that run finishes.
CREATE TABLE IF NOT EXISTS update_progress (
    mailbox_id INTEGER NOT NULL,
    from_cursor TEXT NOT NULL,
    gmail_thread_id TEXT NOT NULL,
    history_id INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (mailbox_id, gmail_thread_id)
);
