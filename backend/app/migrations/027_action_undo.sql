-- 027: Undo an approved action (D78). The item keeps its result ('done'); undone_at says it was taken back,
-- undo_detail says what Undo did or why it could not.
ALTER TABLE action_items ADD COLUMN undone_at TEXT;
ALTER TABLE action_items ADD COLUMN undo_detail TEXT;
