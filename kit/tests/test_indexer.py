from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vector_memory.indexer import _embedding_key, _missing_embedding_keys  # noqa: E402


class EmbeddingReuseTests(unittest.TestCase):
    def test_key_depends_on_title_and_text(self) -> None:
        self.assertEqual(_embedding_key("Título", "corpo"), _embedding_key("Título", "corpo"))
        self.assertNotEqual(_embedding_key("Título", "corpo"), _embedding_key("Título", "corpo2"))
        self.assertNotEqual(_embedding_key("Título", "corpo"), _embedding_key("Outro", "corpo"))

    def test_reusable_keys_are_skipped(self) -> None:
        reusable = {_embedding_key("Título", "igual"): b"\x00" * 4}
        keys = [
            _embedding_key("Título", "igual"),
            _embedding_key("Título", "novo"),
        ]
        self.assertEqual(
            _missing_embedding_keys(keys, reusable),
            [_embedding_key("Título", "novo")],
        )

    def test_duplicate_new_keys_are_embedded_once(self) -> None:
        key = _embedding_key("Título", "repetido")
        self.assertEqual(_missing_embedding_keys([key, key], {}), [key])
        self.assertEqual(_missing_embedding_keys([key, key], {key: b"\x00" * 4}), [])


if __name__ == "__main__":
    unittest.main()
