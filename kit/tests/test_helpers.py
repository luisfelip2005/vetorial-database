from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vector_memory.chunking import _sections, chunking_version  # noqa: E402
from vector_memory.search import _source_clause  # noqa: E402


class ChunkingLineSpanTests(unittest.TestCase):
    def test_sections_keep_heading_line_spans(self) -> None:
        text = "# Title\nbody\n\n## Section A\none\ntwo\n\n## Section B\nthree\n"
        sections = _sections(text)
        self.assertEqual([section[0] for section in sections], ["Title", "Section A", "Section B"])
        self.assertEqual(sections[0][2], 1)
        self.assertEqual(sections[1][2], 4)
        self.assertEqual(sections[2][2], 8)
        self.assertLessEqual(sections[1][3], sections[2][2] - 1)

    def test_chunking_version_includes_runtime_limits(self) -> None:
        settings = SimpleNamespace(chunk_tokens=350, overlap_tokens=50)
        self.assertEqual(
            chunking_version(settings),
            "structural-v6-lines-tokens-350-overlap-50",
        )


class SourceFilterTests(unittest.TestCase):
    def test_source_prefix_uses_exact_prefix(self) -> None:
        clause, params = _source_clause("architecture/")
        self.assertIn("substr(c.source_path, 1, ?) = ?", clause)
        self.assertEqual(params, [len("architecture/"), "architecture/"])

    def test_empty_prefix_adds_no_clause(self) -> None:
        self.assertEqual(_source_clause(None), ("", []))
        self.assertEqual(_source_clause(""), ("", []))


if __name__ == "__main__":
    unittest.main()
