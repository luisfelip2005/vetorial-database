#!/usr/bin/env python3
"""graphify-company — guarda de execução do Graphify para ambiente corporativo.

Regras:
- extração sempre com --code-only e --no-viz;
- GRAPHIFY_BACKEND=none desliga a extração semântica por LLM;
- subcomandos de rede, credenciais e instalação são recusados;
- query log desligado e providers locais do repositório ignorados.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

DENY_SUBCOMMANDS = {
    "add",
    "clone",
    "provider",
    "global",
    "install",
    "uninstall",
    "mcp",
    "merge-graphs",
    "merge-driver",
    "hook-check",
}
ALLOW_SUBCOMMANDS = {
    "query",
    "path",
    "explain",
    "section",
    "diagnose",
    "benchmark",
    "cluster-only",
    "export",
    "update",
}
DENY_FLAGS = {
    "--postgres",
    "--google-workspace",
    "--neo4j-push",
    "--falkordb-push",
    "--watch",
    "--no-gitignore",
    "--backend",
    "--model",
    "--mode",
    "--token-budget",
    "--max-concurrency",
}
FORCE_FLAGS = ["--code-only", "--no-viz"]


def usage() -> str:
    return (
        "Uso: graphify-company [subcomando] ...\n"
        "  extração:  graphify-company .            (força --code-only --no-viz)\n"
        "  consulta:  graphify-company query \"...\"\n"
        "  update:    graphify-company update .\n"
        "Bloqueado: add, clone, provider, install, mcp, --postgres, --google-workspace,\n"
        "           --neo4j-push, --falkordb-push, --watch, --no-gitignore."
    )


def graphify_bin() -> str:
    override = os.environ.get("GRAPHIFY_BIN")
    if override:
        return override
    found = shutil.which("graphify")
    if not found:
        print(
            'graphify não encontrado no PATH. Instale com: uv tool install "graphifyy==0.9.123"',
            file=sys.stderr,
        )
        raise SystemExit(2)
    return found


def guard(argv: list[str]) -> list[str]:
    if not argv:
        print(usage(), file=sys.stderr)
        raise SystemExit(2)
    if argv[0] in {"-h", "--help", "-V", "--version"}:
        return argv

    denied = [flag for flag in argv if flag in DENY_FLAGS]
    if denied:
        print(f"Bloqueado em ambiente corporativo: {' '.join(denied)}", file=sys.stderr)
        raise SystemExit(2)

    first = argv[0]
    if first.startswith("-") or first == "." or os.path.exists(first):
        # Extração de diretório/arquivo: nunca permite passe semântico.
        args = [arg for arg in argv if arg not in FORCE_FLAGS]
        return [*args, *FORCE_FLAGS]

    if first in DENY_SUBCOMMANDS:
        print(
            f"Bloqueado em ambiente corporativo: 'graphify {first}'.\n"
            "Use apenas extração com --code-only, update, query, path, explain, section,\n"
            "diagnose, benchmark, cluster-only ou export local.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    if first not in ALLOW_SUBCOMMANDS:
        print(f"Subcomando não permitido: {first}", file=sys.stderr)
        print(usage(), file=sys.stderr)
        raise SystemExit(2)
    if first == "export" and len(argv) > 1 and argv[1] in {"neo4j", "falkordb"}:
        print(f"Bloqueado em ambiente corporativo: 'graphify export {argv[1]}'.", file=sys.stderr)
        raise SystemExit(2)

    args = list(argv)
    if first == "update":
        args = [arg for arg in args if arg not in FORCE_FLAGS]
    return args


def main(argv: list[str]) -> int:
    args = guard(argv)
    env = os.environ.copy()
    env["GRAPHIFY_BACKEND"] = "none"
    env["GRAPHIFY_QUERY_LOG_DISABLE"] = "1"
    env.pop("GRAPHIFY_ALLOW_LOCAL_PROVIDERS", None)
    try:
        return subprocess.call([graphify_bin(), *args], env=env)
    except FileNotFoundError:
        print("executável do graphify não encontrado", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
