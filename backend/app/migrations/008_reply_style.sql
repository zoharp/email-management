-- 008: "How I reply" — what the app learned from the mail the user sent (who they answer, how fast, how they write,
-- and why they answer some mail and not other mail). App state only: nothing here ever changes Gmail.
-- The AI style per audience is also saved as kind='writing' teachings (key writing-learned-*), so drafts use it.
CREATE TABLE reply_profile (
  user_id      INTEGER PRIMARY KEY REFERENCES users(id),
  facts_json   TEXT NOT NULL,                -- reply_style.facts(): counted from the DB, no AI
  facts_at     TEXT NOT NULL,
  ai_json      TEXT,                         -- reply_style.ReplyStyle from Claude, NULL until the user clicks Learn
  engine       TEXT,                         -- model id, or 'facts' when learned without an API key
  learned_at   TEXT,
  sample_count INTEGER
);
