-- 015: Charges. Money an email says was charged / paid / refunded (amount, currency, card last 4), found by plain text
-- matching in kept mail. Shown as a chip on Review cards (💳 $4.99 · 4400). App state only: nothing here touches Gmail.

CREATE TABLE charges (
  id                INTEGER PRIMARY KEY,
  user_id           INTEGER NOT NULL REFERENCES users(id),
  thread_id         INTEGER NOT NULL REFERENCES threads(id),
  gmail_message_id  TEXT NOT NULL,
  internal_ms       INTEGER NOT NULL,
  kind              TEXT NOT NULL DEFAULT 'charge' CHECK (kind IN ('charge','refund')),
  amount            REAL NOT NULL,
  currency          TEXT NOT NULL,           -- USD, EUR, GBP, ILS
  card_last4        TEXT,                    -- "4400" from "card ending 4400" / "Visa •••• 4400"
  card_brand        TEXT,                    -- Visa, Mastercard, Amex, Discover, PayPal
  note              TEXT,                    -- the words around the amount
  from_domain       TEXT,
  created_at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, gmail_message_id)
);
CREATE INDEX ix_charges_thread ON charges(thread_id, internal_ms);
