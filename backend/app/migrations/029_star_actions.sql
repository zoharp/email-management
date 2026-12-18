-- Star / remove star (R144, D79): two new action kinds. The CHECK on action_items.action cannot be altered, so the table
-- is rebuilt. draft_links points at action_items, and DROP TABLE deletes its rows first (foreign keys are on), so the links
-- are set aside, the table rebuilt under the same ids, and the links put back.
CREATE TEMP TABLE m029_links AS SELECT id, action_item_id FROM draft_links WHERE action_item_id IS NOT NULL;
UPDATE draft_links SET action_item_id = NULL WHERE action_item_id IS NOT NULL;
CREATE TABLE action_items_new (
  id            INTEGER PRIMARY KEY,
  batch_id      INTEGER NOT NULL REFERENCES action_batches(id),
  thread_id     INTEGER NOT NULL REFERENCES threads(id),
  action        TEXT NOT NULL CHECK (action IN ('handled','latest','trash','trash_thread','reply','keep','follow','star','unstar')),
  target_ids    TEXT NOT NULL,
  expected_revision TEXT NOT NULL,
  expected_latest_id TEXT NOT NULL,
  payload       TEXT,
  previous_labels TEXT,
  resulting_labels TEXT,
  result        TEXT NOT NULL DEFAULT 'pending'
                CHECK (result IN ('pending','done','skipped_changed','failed','ambiguous')),
  result_detail TEXT,
  attempts      INTEGER NOT NULL DEFAULT 0,
  finished_at   TEXT,
  undone_at     TEXT,
  undo_detail   TEXT
);
INSERT INTO action_items_new (id, batch_id, thread_id, action, target_ids, expected_revision, expected_latest_id, payload,
  previous_labels, resulting_labels, result, result_detail, attempts, finished_at, undone_at, undo_detail)
  SELECT id, batch_id, thread_id, action, target_ids, expected_revision, expected_latest_id, payload,
  previous_labels, resulting_labels, result, result_detail, attempts, finished_at, undone_at, undo_detail FROM action_items;
DROP TABLE action_items;
ALTER TABLE action_items_new RENAME TO action_items;
UPDATE draft_links SET action_item_id = (SELECT action_item_id FROM m029_links k WHERE k.id = draft_links.id)
  WHERE id IN (SELECT id FROM m029_links);
DROP TABLE m029_links;
