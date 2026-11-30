#!/usr/bin/env python3
"""ks portátil — mesmo CLI da memória vetorial em Windows, macOS e Linux."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

USAGE = """ks — memória vetorial local (portátil)

  index [caminho] [--prune] [--dry-run]  indexa knowledge/ (incremental por hash)
  search "pergunta" [opções]             busca híbrida; --mode semantic espera o modelo
  get DOC [--chunk N]                    expande chunks de um documento indexado
  warmup                                 carrega o modelo neste processo
  health                                 integridade, modelo, chunking e tokens
  stats                                  contagens, modelo, versão, tokens e warmup
  verify                                 checagens de integridade do ambiente
  backup [--keep N]                      backup íntegro (Online Backup API)
  repair [--force]                       verifica e reconstrói o FTS5
  optimize [--vacuum]                    compacta o FTS5 e atualiza estatísticas
  log [--last N] [--stats] [--report]    log e diagnóstico de retrieval
  path                                   mostra a raiz configurada

Variável: KS_ROOT (padrão %USERPROFILE%\\knowledge no Windows, ~/knowledge nos outros).
"""

COMMANDS = {"index", "search", "get", "warmup", "health", "stats", "repair", "optimize", "log"}


def project_root() -> Path:
    configured = os.environ.get("KS_ROOT")
    if configured:
        return Path(configured).expanduser().resolve()
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    return (home / "knowledge").expanduser().resolve()


def venv_python(root: Path) -> Path | None:
    candidates = [
        root / ".venv" / "Scripts" / "python.exe",
        root / ".venv" / "bin" / "python",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def main(argv: list[str]) -> int:
    root = project_root()
    runtime = root / ".opencode" / "knowledge-stack"

    if not argv or argv[0] in {"help", "-h", "--help"}:
        print(USAGE, end="")
        return 0
    if argv[0] == "path":
        print(root)
        return 0

    python = venv_python(root)
    if python is None:
        print(f"venv não encontrado em {root / '.venv'}", file=sys.stderr)
        print("Rode bootstrap_local.py pela raiz do projeto.", file=sys.stderr)
        return 2
    if not (runtime / "vector_memory" / "__init__.py").is_file():
        print(f"Runtime não encontrado em {runtime}", file=sys.stderr)
        return 2

    command, rest = argv[0], argv[1:]
    if command in COMMANDS:
        args = [str(python), "-m", "vector_memory.cli", command, *rest]
    elif command == "verify":
        args = [str(python), str(runtime / "scripts" / "verify_environment.py"), *rest]
    elif command == "backup":
        args = [str(python), str(runtime / "scripts" / "backup_db.py"), *rest]
    else:
        print(f"comando desconhecido: {command}", file=sys.stderr)
        print(USAGE, end="", file=sys.stderr)
        return 2

    env = os.environ.copy()
    env["PYTHONPATH"] = str(runtime) + (
        os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )
    try:
        return subprocess.call(args, cwd=str(root), env=env)
    except FileNotFoundError:
        print(f"executável não encontrado: {args[0]}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
