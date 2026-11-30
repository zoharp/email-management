-- 023: Home. The day the user plans to handle a conversation ("Today" / "This week"), or that they took it off Home.
-- App state only: nothing here ever changes Gmail.
CREATE TABLE home_plans (
  user_id         INTEGER NOT NULL REFERENCES users(id),
  gmail_thread_id TEXT NOT NULL,
  do_date         TEXT,                      -- YYYY-MM-DD; NULL = taken off Home
  latest_message  TEXT,                      -- newest message then: a newer email brings a removed one back
  planned_ms      INTEGER NOT NULL,          -- my reply after this = handled
  PRIMARY KEY (user_id, gmail_thread_id)
);
