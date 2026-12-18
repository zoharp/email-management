-- 044: Deal summary of a prospect (deals.py, R207, D100): deal structure, current terms and how the terms changed,
-- written by Claude from the deal lines of the prospect's conversations. One row per company. App state only, never Gmail.
CREATE TABLE org_deals (
  org_id      INTEGER PRIMARY KEY REFERENCES organizations(id),
  deal_json   TEXT NOT NULL,
  engine      TEXT NOT NULL,
  covered     TEXT NOT NULL DEFAULT '{}',      -- JSON {thread id: latest_message_id it was written from}: changed = new
  updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
