-- R232: every word in the search index with its email count, for spelling fixes in Search (spelling.py).
CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts_vocab USING fts5vocab(messages_fts, 'row');
