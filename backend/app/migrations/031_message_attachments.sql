-- Attachments under each email (R152): [{id, name, mime, size}] as JSON, saved at scan time.
-- NULL = saved before this column: the list is read from Gmail the first time the email is shown (attachments.py).
ALTER TABLE messages ADD COLUMN attachments TEXT;
