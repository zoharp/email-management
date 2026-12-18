-- 026: The action the user picked on a Review card, kept until it runs or a newer email arrives.
-- App state only: nothing here ever changes Gmail (Review actions, then Approve and run, does).
CREATE TABLE review_choices (
  user_id         INTEGER NOT NULL REFERENCES users(id),
  thread_id       INTEGER NOT NULL REFERENCES threads(id),
  message_id      TEXT NOT NULL,             -- the email the card showed
  action          TEXT NOT NULL CHECK (action IN ('reply','follow','keep','latest','handled','trash')),
  PRIMARY KEY (user_id, thread_id)
);
