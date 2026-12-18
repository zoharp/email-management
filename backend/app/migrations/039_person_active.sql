-- Person status on the People grid (R189): 1 = active, 0 = not active (left the company, no longer a contact).
-- App state only; changed from the People grid or the person page.
ALTER TABLE people ADD COLUMN active INTEGER NOT NULL DEFAULT 1;
