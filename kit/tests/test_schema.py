from __future__ import annotations

import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SchemaTests(unittest.TestCase):
    def test_schema_and_fts_triggers(self) -> None:
        conn = sqlite3.connect(":memory:")
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
            columns = {
                row[1] for row in conn.execute("PRAGMA table_info(memory_chunks)").fetchall()
            }
            self.assertLessEqual({"start_line", "end_line"}, columns)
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
                (
                    doc_id,
                    "Autenticação",
                    "example.md",
                    "Como gerar token de acesso",
                    "chunk-hash",
                    b"\x00",
                    "test-model",
                ),
            )
            found = conn.execute(
                "SELECT rowid FROM memory_chunks_fts WHERE memory_chunks_fts MATCH 'token'"
            ).fetchone()
            self.assertIsNotNone(found)
            conn.execute("DELETE FROM memory_documents WHERE id = ?", (doc_id,))
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM memory_chunks").fetchone()[0], 0)
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM memory_chunks_fts").fetchone()[0], 0
            )
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
