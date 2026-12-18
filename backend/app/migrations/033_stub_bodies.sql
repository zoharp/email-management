-- Emails whose text/plain part is only a stub (e.g. Stripe / Supabase invoices: the plain part holds just the subject,
-- the real text is in the HTML part) were saved with that stub as body_text. Gmail's preview (snippet) is longer and
-- holds the real text ("$119.27 has been charged ..."), so use it. New mail is parsed right (gmail/parse.py, R161).
CREATE TEMP TABLE stub_bodies AS SELECT id FROM messages
  WHERE body_text IS NOT NULL AND snippet IS NOT NULL AND length(trim(body_text)) < length(trim(snippet));
INSERT INTO messages_fts(messages_fts, rowid, subject, body_text, from_name)
  SELECT 'delete', id, subject, body_text, from_name FROM messages WHERE id IN (SELECT id FROM stub_bodies);
UPDATE messages SET body_text = snippet WHERE id IN (SELECT id FROM stub_bodies);
INSERT INTO messages_fts(rowid, subject, body_text, from_name)
  SELECT id, subject, body_text, from_name FROM messages WHERE id IN (SELECT id FROM stub_bodies);
DROP TABLE stub_bodies;
