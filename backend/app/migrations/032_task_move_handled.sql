-- Task: "Move to Handled when done" (R154). 1 = when the task is marked Done, its conversation's Inbox mail is moved to
-- 0. Handled, through the normal preview → confirm → guard path, started by the user's own Done click.
ALTER TABLE tasks ADD COLUMN move_handled INTEGER NOT NULL DEFAULT 0;
