-- 0.1.43: a topic can have an icon (an emoji), picked in Add to topic / New topic or on the topic page (R143).
ALTER TABLE topics ADD COLUMN icon TEXT;
