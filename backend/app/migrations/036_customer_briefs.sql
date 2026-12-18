-- 036: Customer summary (customers.py, R168, D86). One running summary per company, written by Claude from the summaries
-- of its conversations. App state only, never Gmail.
CREATE TABLE org_briefs (
  org_id      INTEGER PRIMARY KEY REFERENCES organizations(id),
  brief_json  TEXT NOT NULL,
  engine      TEXT NOT NULL,
  covered     TEXT NOT NULL DEFAULT '{}',      -- JSON {thread id: latest_message_id it was written from}: changed = new
  updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
