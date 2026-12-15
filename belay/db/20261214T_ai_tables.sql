-- Tables for the AI features (Ask Belay, Catch me up).
-- Applied on startup by ai.retrieval.init_ai_schema(); every statement is idempotent.

-- Keyword index over message bodies (BM25 ranking). External-content table:
-- the text lives in `messages`, the triggers below keep the index in step.
CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
  body,
  content='messages',
  content_rowid='id',
  tokenize='porter unicode61'
);

CREATE TRIGGER IF NOT EXISTS messages_fts_insert AFTER INSERT ON messages BEGIN
  INSERT INTO messages_fts(rowid, body) VALUES (new.id, new.body);
END;

CREATE TRIGGER IF NOT EXISTS messages_fts_delete AFTER DELETE ON messages BEGIN
  INSERT INTO messages_fts(messages_fts, rowid, body) VALUES ('delete', old.id, old.body);
END;

CREATE TRIGGER IF NOT EXISTS messages_fts_update AFTER UPDATE OF body ON messages BEGIN
  INSERT INTO messages_fts(messages_fts, rowid, body) VALUES ('delete', old.id, old.body);
  INSERT INTO messages_fts(rowid, body) VALUES (new.id, new.body);
END;

-- Dense vectors for semantic search, filled lazily when VOYAGE_API_KEY is set.
-- `vector` is little-endian float32, L2-normalised, so cosine = dot product.
CREATE TABLE IF NOT EXISTS message_embeddings (
  message_id INTEGER PRIMARY KEY,
  model VARCHAR(80) NOT NULL,
  vector BLOB NOT NULL,
  FOREIGN KEY(message_id) REFERENCES messages(id) ON DELETE CASCADE
);

-- Where the user had read up to when their current visit to a channel began.
-- The client posts a last_read heartbeat every second while a channel is open,
-- so a gap in heartbeats marks the start of a new visit (see ai/visits.py).
CREATE TABLE IF NOT EXISTS channel_visits (
  user_id INTEGER NOT NULL,
  channel_id INTEGER NOT NULL,
  read_before_visit INTEGER NOT NULL DEFAULT 0,
  last_heartbeat REAL NOT NULL,
  PRIMARY KEY(user_id, channel_id),
  FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
  FOREIGN KEY(channel_id) REFERENCES channels(id) ON DELETE CASCADE
);
