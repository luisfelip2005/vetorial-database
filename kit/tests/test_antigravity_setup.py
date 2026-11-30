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

    def test_launcher_is_used_when_present(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            (project / ".venv" / "bin").mkdir(parents=True)
            (project / ".venv" / "bin" / "python").touch()
            (project / "bin").mkdir()
            launcher = project / "bin" / "mcp_entry.py"
            launcher.write_text("# entry", encoding="utf-8")
            entry = mcp.build_entry(project)
            self.assertEqual(entry["args"], [str(launcher)])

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


def load_tool(name: str):
    path = ROOT.parent / "tools" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


guard = load_tool("graphify_company")
caveman = load_script("install_antigravity_caveman")


class GraphifyGuardTests(unittest.TestCase):
    def test_extraction_is_forced_to_code_only(self) -> None:
        self.assertEqual(guard.guard(["."]), [".", "--code-only", "--no-viz"])

    def test_query_is_untouched(self) -> None:
        self.assertEqual(guard.guard(["query", "autenticação"]), ["query", "autenticação"])

    def test_network_and_install_subcommands_are_blocked(self) -> None:
        for argv in (["add", "https://x"], ["clone", "https://github.com/x/y"], ["install"], ["provider", "list"], ["export", "neo4j"]):
            with self.assertRaises(SystemExit):
                guard.guard(argv)

    def test_dangerous_flags_are_blocked(self) -> None:
        for flag in ("--postgres", "--google-workspace", "--neo4j-push", "--watch", "--no-gitignore", "--backend", "--mode"):
            with self.assertRaises(SystemExit):
                guard.guard([".", flag])


class CavemanVendorTests(unittest.TestCase):
    def test_vendored_skills_match_checksums(self) -> None:
        expected = caveman.load_checksums()
        sources = caveman.verify_sources(expected)
        self.assertEqual(sorted(sources), ["caveman", "megacave", "ultracave"])

    def test_global_destination(self) -> None:
        root = caveman.destination_root("global", Path("/tmp/project"))
        self.assertEqual(root.name, "skills")
        self.assertIn(".gemini", str(root))


class AntigravityTemplateTests(unittest.TestCase):
    def test_required_templates_exist(self) -> None:
        templates = ROOT / "templates" / "antigravity"
        for relative in (
            "AGENTS.block.md",
            "rules/graphify.md",
            "workflows/graphify.md",
            "skills/vector-memory/SKILL.md",
            "skills/graphify/SKILL.md",
        ):
            self.assertTrue((templates / relative).is_file(), relative)

    def test_rule_has_always_on_trigger(self) -> None:
        text = (ROOT / "templates" / "antigravity" / "rules" / "graphify.md").read_text(encoding="utf-8")
        self.assertIn("trigger: always_on", text)
