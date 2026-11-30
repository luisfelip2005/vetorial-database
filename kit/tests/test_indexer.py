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


class SecretScanTests(unittest.TestCase):
    def test_sensitive_names(self) -> None:
        from vector_memory.indexer import _is_sensitive_name

        for name in (".env", ".env.local", "prod.pem", "server.key", "id_rsa", "credentials.json", "secrets.yaml"):
            self.assertTrue(_is_sensitive_name(Path(name)), name)
        for name in ("README.md", "runbook.txt", "architecture.md", "key-rotation.md"):
            self.assertFalse(_is_sensitive_name(Path(name)), name)

    def test_sensitive_content(self) -> None:
        from vector_memory.indexer import _looks_sensitive

        self.assertTrue(_looks_sensitive(b"-----BEGIN RSA PRIVATE KEY-----\n"))
        self.assertTrue(_looks_sensitive(b"key=AKIA" + b"A" * 16))
        self.assertTrue(_looks_sensitive(b"token=ghp_" + b"a" * 24))
        self.assertTrue(_looks_sensitive(b"api=sk-ant-" + b"a" * 24))
        self.assertFalse(_looks_sensitive(b"# Documento\nComo rotacionar chaves com seguranca.\n"))
