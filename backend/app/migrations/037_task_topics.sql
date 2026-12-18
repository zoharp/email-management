-- Topics on a task that has no email (R169). A task with an email takes its conversation's topics (topic_threads);
-- a task made by hand has no conversation, so its topics are kept here. Removed with the task or the topic.
CREATE TABLE task_topics (
  task_id  INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
  PRIMARY KEY (task_id, topic_id)
);
CREATE INDEX task_topics_topic ON task_topics(topic_id);
