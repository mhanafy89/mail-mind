PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS pst_archives (
  id TEXT PRIMARY KEY, source_name TEXT NOT NULL, source_size INTEGER NOT NULL CHECK(source_size >= 0),
  source_sha256 TEXT NOT NULL, imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, parser_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS folders (
  id TEXT PRIMARY KEY, archive_id TEXT NOT NULL REFERENCES pst_archives(id) ON DELETE CASCADE,
  parent_id TEXT REFERENCES folders(id) ON DELETE CASCADE, display_name TEXT NOT NULL, path TEXT NOT NULL,
  source_key TEXT, UNIQUE(archive_id, path)
);
CREATE TABLE IF NOT EXISTS messages (
  id TEXT PRIMARY KEY, archive_id TEXT NOT NULL REFERENCES pst_archives(id) ON DELETE CASCADE,
  folder_id TEXT REFERENCES folders(id) ON DELETE SET NULL, source_key TEXT NOT NULL, content_sha256 TEXT NOT NULL,
  internet_message_id TEXT, subject TEXT, sender_name TEXT, sender_address TEXT, recipients_json TEXT NOT NULL DEFAULT '[]',
  sent_at TEXT, received_at TEXT, body_text TEXT, body_html TEXT, import_status TEXT NOT NULL DEFAULT 'complete',
  UNIQUE(archive_id, source_key)
);
CREATE INDEX IF NOT EXISTS idx_messages_message_id ON messages(internet_message_id);
CREATE INDEX IF NOT EXISTS idx_messages_content_hash ON messages(content_sha256);
CREATE TABLE IF NOT EXISTS attachments (
  id TEXT PRIMARY KEY, message_id TEXT NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
  source_key TEXT NOT NULL, filename TEXT, mime_type TEXT, byte_size INTEGER NOT NULL CHECK(byte_size >= 0),
  sha256 TEXT, extracted_relative_path TEXT, is_embedded_message INTEGER NOT NULL DEFAULT 0,
  UNIQUE(message_id, source_key)
);
CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(message_id UNINDEXED, subject, sender, body_text, content='');
