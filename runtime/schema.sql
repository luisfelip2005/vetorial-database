-- OpenCode Project Memory: SQLite em arquivo + SQLite-Vector + FTS5.
-- A extensão SQLite-Vector é carregada pelo runtime Python, não por este schema.
-- VECTOR_MEMORY_DIMENSION deve coincidir com o modelo de embeddings configurado.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS memory_documents (
    id TEXT PRIMARY KEY,
    source_path TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    embedding_model TEXT NOT NULL,
    chunking_version TEXT NOT NULL,
    indexed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS memory_chunks (
    id INTEGER PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES memory_documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    title TEXT NOT NULL,
    source_path TEXT NOT NULL,
    content TEXT NOT NULL CHECK (length(trim(content)) > 0),
    token_count INTEGER NOT NULL CHECK (token_count > 0),
    start_line INTEGER,
    end_line INTEGER,
    content_sha256 TEXT NOT NULL,
    embedding BLOB NOT NULL,
    embedding_model TEXT NOT NULL,
    UNIQUE(document_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS memory_chunks_document_idx
    ON memory_chunks(document_id, chunk_index);

CREATE INDEX IF NOT EXISTS memory_chunks_source_idx
    ON memory_chunks(source_path);

CREATE VIRTUAL TABLE IF NOT EXISTS memory_chunks_fts USING fts5(
    title,
    content,
    source_path UNINDEXED,
    content='memory_chunks',
    content_rowid='id',
    tokenize='unicode61'
);

CREATE TRIGGER IF NOT EXISTS memory_chunks_ai AFTER INSERT ON memory_chunks BEGIN
    INSERT INTO memory_chunks_fts(rowid, title, content, source_path)
    VALUES (new.id, new.title, new.content, new.source_path);
END;

CREATE TRIGGER IF NOT EXISTS memory_chunks_ad AFTER DELETE ON memory_chunks BEGIN
    INSERT INTO memory_chunks_fts(memory_chunks_fts, rowid, title, content, source_path)
    VALUES ('delete', old.id, old.title, old.content, old.source_path);
END;

CREATE TRIGGER IF NOT EXISTS memory_chunks_au AFTER UPDATE ON memory_chunks BEGIN
    INSERT INTO memory_chunks_fts(memory_chunks_fts, rowid, title, content, source_path)
    VALUES ('delete', old.id, old.title, old.content, old.source_path);
    INSERT INTO memory_chunks_fts(rowid, title, content, source_path)
    VALUES (new.id, new.title, new.content, new.source_path);
END;

CREATE TABLE IF NOT EXISTS memory_metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

INSERT OR IGNORE INTO memory_metadata(key, value)
VALUES ('schema_version', '1');
