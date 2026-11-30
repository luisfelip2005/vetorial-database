from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def load_script(name: str):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


mcp = load_script("install_antigravity_mcp")
rules = load_script("install_antigravity_rules")


class AntigravityMcpTests(unittest.TestCase):
    def test_entry_is_windows_safe_and_restricted(self) -> None:
        project = Path("/tmp/knowledge")
        entry = mcp.build_entry(project)
        self.assertEqual(entry["args"], ["-m", "vector_memory.mcp_server"])
        self.assertEqual(entry["cwd"], str(project))
        self.assertEqual(entry["env"], {"PYTHONPATH": str(project / ".opencode" / "knowledge-stack")})
        self.assertEqual(entry["enabledTools"], mcp.TOOLS)
        self.assertEqual(len(entry["enabledTools"]), 6)
        self.assertIn("python", Path(entry["command"]).name)

    def test_merge_preserves_other_servers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mcp_config.json"
            path.write_text(
                json.dumps({"mcpServers": {"outro": {"command": "node"}}}),
                encoding="utf-8",
            )
            config = mcp.load_config(path)
            config["mcpServers"]["project_memory"] = mcp.build_entry(Path("/tmp/knowledge"))
            mcp.write_config(path, config)
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["mcpServers"]["outro"], {"command": "node"})
            self.assertIn("project_memory", saved["mcpServers"])

    def test_default_config_has_empty_servers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config = mcp.load_config(Path(tmp) / "missing.json")
            self.assertEqual(config, {"mcpServers": {}})

    def test_invalid_json_aborts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "broken.json"
            path.write_text("{not json", encoding="utf-8")
            with self.assertRaises(SystemExit):
                mcp.load_config(path)


class AntigravityRulesTests(unittest.TestCase):
    def test_merge_adds_and_updates_block(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "AGENTS.md"
            target.write_text("# Regras da empresa\n\n- item\n", encoding="utf-8")
            rules.merge_agents(target, "## Memória\n- regra", dry_run=False)
            first = target.read_text(encoding="utf-8")
            self.assertIn("Regras da empresa", first)
            self.assertIn(rules.MARKER_START, first)

            rules.merge_agents(target, "## Memória\n- regra nova", dry_run=False)
            second = target.read_text(encoding="utf-8")
            self.assertEqual(second.count(rules.MARKER_START), 1)
            self.assertIn("regra nova", second)
            self.assertNotIn("- regra\n", second)

    def test_incomplete_markers_abort(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "AGENTS.md"
            target.write_text(f"{rules.MARKER_START}\nquebrado\n", encoding="utf-8")
            with self.assertRaises(SystemExit):
                rules.merge_agents(target, "corpo", dry_run=False)


if __name__ == "__main__":
    unittest.main()
