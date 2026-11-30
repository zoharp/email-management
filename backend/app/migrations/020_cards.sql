-- 020: Person and company cards. `notes` = About (facts: who they are, contract, history); `instructions` = how to
-- work with them, in the user's own words (language, tone, what to always / never do). Both are used when Claude
-- writes a reply to them. App state only: nothing here changes Gmail.

ALTER TABLE people ADD COLUMN instructions TEXT;
ALTER TABLE organizations ADD COLUMN instructions TEXT;

-- people.notes was labelled "How to deal with them": it moves to instructions, About starts empty.
UPDATE people SET instructions = notes, notes = NULL WHERE notes IS NOT NULL AND trim(notes) != '';
