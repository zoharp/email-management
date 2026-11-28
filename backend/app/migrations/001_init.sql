-- Orcanos Mail — initial schema. All timestamps are UTC ISO-8601 strings or epoch ms (internal_ms).
-- Every row is scoped by user_id (multi-user ready, D4) and, where relevant, mailbox_id.

CREATE TABLE users (
  id            INTEGER PRIMARY KEY,
  email         TEXT NOT NULL UNIQUE,
  name          TEXT,
  created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE TABLE mailboxes (
  id                 INTEGER PRIMARY KEY,
  user_id            INTEGER NOT NULL REFERENCES users(id),
  email              TEXT NOT NULL,
  mode               TEXT NOT NULL DEFAULT 'fake' CHECK (mode IN ('fake','live')),
  timezone           TEXT NOT NULL DEFAULT 'America/New_York',
  handled_label_id   TEXT,
  handled_label_name TEXT NOT NULL DEFAULT '0. Handled',
  token_ref          TEXT,              -- reference to the encrypted token store, never the token
  history_cursor     TEXT,
  last_sync_at       TEXT,
  sync_status        TEXT NOT NULL DEFAULT 'never',
  UNIQUE (user_id, email)
);

CREATE TABLE settings (
  user_id   INTEGER NOT NULL REFERENCES users(id),
  key       TEXT NOT NULL,
  value     TEXT NOT NULL,
  PRIMARY KEY (user_id, key)
);

-- ---------- CRM ----------
CREATE TABLE organizations (
  id          INTEGER PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES users(id),
  key         TEXT NOT NULL,             -- stable id used in Markdown export
  name        TEXT NOT NULL,
  kind        TEXT NOT NULL DEFAULT 'unknown'
              CHECK (kind IN ('customer','prospect','lead','vendor','partner','former','internal','newsletter','unknown')),
  owner       TEXT,
  since       TEXT,
  notes       TEXT,
  UNIQUE (user_id, key)
);
CREATE TABLE org_domains (
  org_id   INTEGER NOT NULL REFERENCES organizations(id) ON DELETE CASCADE,
  domain   TEXT NOT NULL,
  PRIMARY KEY (org_id, domain)
);
CREATE INDEX ix_org_domains_domain ON org_domains(domain);

CREATE TABLE people (
  id          INTEGER PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES users(id),
  key         TEXT NOT NULL,
  name        TEXT NOT NULL,
  org_id      INTEGER REFERENCES organizations(id),
  role        TEXT,
  relationship TEXT,
  importance  TEXT NOT NULL DEFAULT 'normal' CHECK (importance IN ('vip','normal','low')),
  notes       TEXT,                     -- how to deal with this person (shown in the thread view, used for drafts)
  last_verified TEXT,
  UNIQUE (user_id, key)
);
CREATE TABLE person_emails (
  person_id  INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
  email      TEXT NOT NULL,             -- normalized lower-case
  confirmed  INTEGER NOT NULL DEFAULT 1, -- 0 = inferred alias waiting for the user
  PRIMARY KEY (person_id, email)
);
CREATE INDEX ix_person_emails_email ON person_emails(email);

-- ---------- Mail mirror ----------
CREATE TABLE threads (
  id               INTEGER PRIMARY KEY,
  mailbox_id       INTEGER NOT NULL REFERENCES mailboxes(id),
  gmail_thread_id  TEXT NOT NULL,
  subject          TEXT,
  org_id           INTEGER REFERENCES organizations(id),
  latest_message_id TEXT,
  latest_ms        INTEGER,
  revision         TEXT,                -- hash of (message ids + labels); changes when the thread changes
  summary          TEXT,
  message_count    INTEGER NOT NULL DEFAULT 0,
  sender_key       TEXT,                -- from-address + subject template, for repeat detection
  excluded         TEXT,                -- NULL = kept; else junk | promo | bulk | auto | repeat_older | spam
  UNIQUE (mailbox_id, gmail_thread_id)
);
CREATE INDEX ix_threads_sender_key ON threads(mailbox_id, sender_key);
CREATE INDEX ix_threads_org ON threads(org_id, latest_ms);

CREATE TABLE messages (
  id                INTEGER PRIMARY KEY,
  mailbox_id        INTEGER NOT NULL REFERENCES mailboxes(id),
  gmail_message_id  TEXT NOT NULL,
  thread_id         INTEGER NOT NULL REFERENCES threads(id),
  internal_ms       INTEGER NOT NULL,
  direction         TEXT NOT NULL CHECK (direction IN ('in','out','draft')),
  from_email        TEXT,
  from_name         TEXT,
  to_emails         TEXT,               -- JSON array
  cc_emails         TEXT,               -- JSON array
  reply_to          TEXT,
  subject           TEXT,
  snippet           TEXT,
  body_text         TEXT,               -- sanitized plain-text cache (optional, retention setting)
  rfc_message_id    TEXT,
  in_reply_to       TEXT,
  person_id         INTEGER REFERENCES people(id),
  is_bulk           INTEGER NOT NULL DEFAULT 0,  -- List-Unsubscribe / Precedence bulk / Auto-Submitted
  words             INTEGER NOT NULL DEFAULT 0,  -- words in the new (unquoted) text
  UNIQUE (mailbox_id, gmail_message_id)
);
CREATE INDEX ix_messages_thread ON messages(thread_id, internal_ms);
CREATE INDEX ix_messages_time ON messages(mailbox_id, internal_ms);
CREATE INDEX ix_messages_person ON messages(person_id, internal_ms);

CREATE TABLE message_labels (
  message_id  INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
  label_id    TEXT NOT NULL,
  PRIMARY KEY (message_id, label_id)
);
CREATE INDEX ix_message_labels_label ON message_labels(label_id);

CREATE TABLE labels (
  mailbox_id  INTEGER NOT NULL REFERENCES mailboxes(id),
  label_id    TEXT NOT NULL,
  name        TEXT NOT NULL,
  PRIMARY KEY (mailbox_id, label_id)
);

-- Keyword search (D7). Embeddings (sqlite-vec) come in milestone 6.
CREATE VIRTUAL TABLE messages_fts USING fts5(subject, body_text, from_name, content='messages', content_rowid='id', tokenize='unicode61 remove_diacritics 2');

-- ---------- Review ----------
CREATE TABLE review_runs (
  id          INTEGER PRIMARY KEY,
  mailbox_id  INTEGER NOT NULL REFERENCES mailboxes(id),
  scope       TEXT NOT NULL,            -- today | range | backlog | historical
  timezone    TEXT NOT NULL,
  window_start_ms INTEGER,
  window_end_ms   INTEGER,
  started_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  finished_at TEXT,
  coverage    TEXT,                     -- complete | incomplete
  status      TEXT NOT NULL DEFAULT 'running'
);

CREATE TABLE recommendations (
  id            INTEGER PRIMARY KEY,
  run_id        INTEGER NOT NULL REFERENCES review_runs(id),
  thread_id     INTEGER NOT NULL REFERENCES threads(id),
  eligible_message_id TEXT NOT NULL,     -- newest eligible Inbox message (gmail id)
  older_eligible_ids  TEXT NOT NULL DEFAULT '[]', -- JSON array
  thread_revision TEXT NOT NULL,
  disposition   TEXT NOT NULL CHECK (disposition IN ('reply','follow','keep','latest','handled','trash')),
  reason        TEXT,
  priority      TEXT NOT NULL DEFAULT 'P3' CHECK (priority IN ('P1','P2','P3')),
  next_action   TEXT,
  owner         TEXT,
  suggested_reply TEXT,
  evidence_ids  TEXT NOT NULL DEFAULT '[]',
  rules_version TEXT,
  user_disposition TEXT,                 -- the user's manual choice for this review
  UNIQUE (run_id, thread_id)
);

-- ---------- Tasks ----------
CREATE TABLE tasks (
  id          INTEGER PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES users(id),
  thread_id   INTEGER REFERENCES threads(id),
  source_message_id TEXT,
  org_id      INTEGER REFERENCES organizations(id),
  title       TEXT NOT NULL,
  next_action TEXT,
  priority    TEXT NOT NULL DEFAULT 'P2' CHECK (priority IN ('P1','P2','P3')),
  owner       TEXT,
  due_date    TEXT,                     -- YYYY-MM-DD in the user's timezone
  waiting_on  TEXT,
  status      TEXT NOT NULL DEFAULT 'Open' CHECK (status IN ('Open','Waiting','Done','Canceled')),
  notes       TEXT,
  dedup_key   TEXT,
  created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, dedup_key)
);

-- ---------- Knowledge ----------
CREATE TABLE knowledge_items (
  id          INTEGER PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES users(id),
  key         TEXT NOT NULL,
  kind        TEXT NOT NULL CHECK (kind IN ('open_issue','decision','fact','recurring_issue')),
  org_id      INTEGER REFERENCES organizations(id),
  title       TEXT NOT NULL,
  status      TEXT NOT NULL DEFAULT 'open',
  state       TEXT NOT NULL DEFAULT 'proposed' CHECK (state IN ('proposed','confirmed','rejected')),
  owner       TEXT,
  due_date    TEXT,
  confidence  REAL,
  observed_on TEXT,
  last_verified TEXT,
  UNIQUE (user_id, key)
);
CREATE TABLE knowledge_sources (
  item_id     INTEGER NOT NULL REFERENCES knowledge_items(id) ON DELETE CASCADE,
  thread_id   INTEGER REFERENCES threads(id),
  gmail_message_id TEXT,
  observed_on TEXT,
  note        TEXT
);
CREATE TABLE knowledge_revisions (
  id        INTEGER PRIMARY KEY,
  item_id   INTEGER NOT NULL REFERENCES knowledge_items(id) ON DELETE CASCADE,
  snapshot  TEXT NOT NULL,              -- JSON of the previous values
  changed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

-- ---------- Rules and teaching ----------
CREATE TABLE rules (
  id        INTEGER PRIMARY KEY,
  user_id   INTEGER NOT NULL REFERENCES users(id),
  key       TEXT NOT NULL,
  state     TEXT NOT NULL DEFAULT 'proposed' CHECK (state IN ('proposed','enabled','disabled')),
  current_version INTEGER NOT NULL DEFAULT 1,
  UNIQUE (user_id, key)
);
CREATE TABLE rule_versions (
  rule_id    INTEGER NOT NULL REFERENCES rules(id) ON DELETE CASCADE,
  version    INTEGER NOT NULL,
  text       TEXT NOT NULL,             -- plain English
  scope      TEXT NOT NULL,             -- JSON {type: thread|sender|org|category, value}
  conditions TEXT NOT NULL,             -- JSON
  disposition TEXT NOT NULL,
  priority   INTEGER NOT NULL DEFAULT 100,
  author     TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  PRIMARY KEY (rule_id, version)
);
CREATE TABLE feedback (
  id        INTEGER PRIMARY KEY,
  recommendation_id INTEGER NOT NULL REFERENCES recommendations(id),
  suggested TEXT NOT NULL,
  selected  TEXT NOT NULL,
  note      TEXT,
  recurring INTEGER NOT NULL DEFAULT 0,
  rule_proposal_id INTEGER REFERENCES rules(id),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

-- ---------- Playbook (user-managed, editable in the app, Markdown import/export) ----------
-- Sender rules: how to treat specific senders / domains / subjects. Checked before the built-in heuristics.
CREATE TABLE sender_rules (
  id         INTEGER PRIMARY KEY,
  user_id    INTEGER NOT NULL REFERENCES users(id),
  match_type TEXT NOT NULL CHECK (match_type IN ('email','domain','subject')),
  pattern    TEXT NOT NULL,             -- exact email, domain, or case-insensitive subject substring
  treatment  TEXT NOT NULL CHECK (treatment IN ('junk','keep','important','handled','trash')),
  note       TEXT,
  enabled    INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, match_type, pattern)
);
-- Free-text playbook pages: tone and style, how to answer customers, escalation, ... (Markdown).
CREATE TABLE playbook_pages (
  id        INTEGER PRIMARY KEY,
  user_id   INTEGER NOT NULL REFERENCES users(id),
  key       TEXT NOT NULL,
  title     TEXT NOT NULL,
  kind      TEXT NOT NULL DEFAULT 'general' CHECK (kind IN ('tone','treatment','spam','people','general')),
  body_md   TEXT NOT NULL DEFAULT '',
  enabled   INTEGER NOT NULL DEFAULT 1,
  version   INTEGER NOT NULL DEFAULT 1,
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (user_id, key)
);
CREATE TABLE playbook_revisions (
  page_id   INTEGER NOT NULL REFERENCES playbook_pages(id) ON DELETE CASCADE,
  version   INTEGER NOT NULL,
  body_md   TEXT NOT NULL,
  changed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  PRIMARY KEY (page_id, version)
);

-- ---------- Learned topics ("learn X and document what you learned") ----------
CREATE TABLE topics (
  id          INTEGER PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES users(id),
  key         TEXT NOT NULL,
  title       TEXT NOT NULL,
  query       TEXT NOT NULL,            -- what to look for in mail (words, account:, from:)
  brief_md    TEXT NOT NULL DEFAULT '',
  brief_json  TEXT,                     -- structured brief (facts, decisions, open issues, timeline, people)
  sources     TEXT NOT NULL DEFAULT '[]', -- JSON [{n, gmail_thread_id, gmail_message_id, subject, from, date}]
  engine      TEXT,                     -- claude model id, or 'extractive' when no API key
  learned_at  TEXT,
  last_message_ms INTEGER,              -- newest message used; a newer match means the brief is out of date
  version     INTEGER NOT NULL DEFAULT 0,
  UNIQUE (user_id, key)
);
CREATE TABLE topic_revisions (
  topic_id  INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
  version   INTEGER NOT NULL,
  brief_md  TEXT NOT NULL,
  learned_at TEXT,
  PRIMARY KEY (topic_id, version)
);

-- ---------- Gmail writes (only via guard) ----------
CREATE TABLE action_batches (
  id            INTEGER PRIMARY KEY,
  mailbox_id    INTEGER NOT NULL REFERENCES mailboxes(id),
  idempotency_key TEXT NOT NULL UNIQUE,
  confirm_hash  TEXT NOT NULL,          -- sha256 of the one-time confirm token shown in the preview
  status        TEXT NOT NULL DEFAULT 'previewed'
                CHECK (status IN ('previewed','approved','running','done','partial','failed','expired')),
  actor         TEXT NOT NULL,
  created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  approved_at   TEXT,
  finished_at   TEXT
);
CREATE TABLE action_items (
  id            INTEGER PRIMARY KEY,
  batch_id      INTEGER NOT NULL REFERENCES action_batches(id),
  thread_id     INTEGER NOT NULL REFERENCES threads(id),
  action        TEXT NOT NULL CHECK (action IN ('handled','latest','trash','trash_thread','reply','keep','follow')),
  target_ids    TEXT NOT NULL,          -- JSON array of gmail message ids
  expected_revision TEXT NOT NULL,
  expected_latest_id TEXT NOT NULL,
  payload       TEXT,                   -- JSON (draft text, recipients, task fields)
  previous_labels TEXT,
  resulting_labels TEXT,
  result        TEXT NOT NULL DEFAULT 'pending'
                CHECK (result IN ('pending','done','skipped_changed','failed','ambiguous')),
  result_detail TEXT,
  attempts      INTEGER NOT NULL DEFAULT 0,
  finished_at   TEXT
);
CREATE TABLE draft_links (
  id            INTEGER PRIMARY KEY,
  mailbox_id    INTEGER NOT NULL REFERENCES mailboxes(id),
  thread_id     INTEGER NOT NULL REFERENCES threads(id),
  reply_parent_id TEXT NOT NULL,
  gmail_draft_id TEXT NOT NULL,
  content_hash  TEXT NOT NULL,
  action_item_id INTEGER REFERENCES action_items(id),
  created_at    TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  UNIQUE (mailbox_id, gmail_draft_id)
);
