-- Kept conversations of the last 60 days with an email whose text 033 took from Gmail's preview are read again from
-- Gmail (read-only) at the next update, so a receipt gets its full text (card ending 4242) and its charge is found
-- again (R161). sync.apply_rules empties this list.
CREATE TABLE reread_threads (thread_id INTEGER PRIMARY KEY);
INSERT OR IGNORE INTO reread_threads SELECT m.thread_id FROM messages m JOIN threads t ON t.id = m.thread_id
  WHERE t.excluded IS NULL AND m.body_text IS NOT NULL AND m.body_text = m.snippet
  AND m.internal_ms >= (strftime('%s','now') - 60 * 86400) * 1000;
