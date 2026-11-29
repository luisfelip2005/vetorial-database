from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_schema_and_fts_triggers() -> None:
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
        doc_id = "doc-test"
        conn.execute(
            "INSERT INTO memory_documents "
            "(id, source_path, title, content_sha256, embedding_model, chunking_version) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (doc_id, "example.md", "Autenticação", "hash", "test-model", "v1"),
        )
        conn.execute(
            "INSERT INTO memory_chunks "
            "(document_id, chunk_index, title, source_path, content, token_count, "
            "content_sha256, embedding, embedding_model) "
            "VALUES (?, 0, ?, ?, ?, 2, ?, ?, ?)",
            (doc_id, "Autenticação", "example.md", "Como gerar token de acesso", "chunk-hash", b"\x00", "test-model"),
        )
        found = conn.execute(
            "SELECT rowid FROM memory_chunks_fts WHERE memory_chunks_fts MATCH 'token'"
        ).fetchone()
        assert found is not None
        conn.execute("DELETE FROM memory_documents WHERE id = ?", (doc_id,))
        assert conn.execute("SELECT COUNT(*) FROM memory_chunks").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM memory_chunks_fts").fetchone()[0] == 0
    finally:
        conn.close()
