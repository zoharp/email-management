-- 019: People the user hid from one topic's "People involved" (by email). Their conversations stay unless the user
-- also takes those out. App state only.
CREATE TABLE topic_people_hidden (
  topic_id  INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
  email     TEXT NOT NULL,
  PRIMARY KEY (topic_id, email)
);
