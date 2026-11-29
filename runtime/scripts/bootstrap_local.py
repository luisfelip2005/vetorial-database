from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = Path.cwd().resolve()
VENV = PROJECT_ROOT / ".venv"
REQUIREMENTS = KIT_ROOT / "requirements.txt"


def run(command: list[str], *, env: dict[str, str] | None = None) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=PROJECT_ROOT, env=env, check=True)


def main() -> int:
    if sys.version_info < (3, 10):
        print("ERRO: bootstrap requer Python 3.10 ou superior.", file=sys.stderr)
        return 2
    if not REQUIREMENTS.is_file():
        print(f"ERRO: requirements não encontrado no kit: {REQUIREMENTS}", file=sys.stderr)
        return 2

    if not VENV.exists():
        run([sys.executable, "-m", "venv", str(VENV)])

    if os.name == "nt":
        python = VENV / "Scripts" / "python.exe"
    else:
        python = VENV / "bin" / "python"

    env = os.environ.copy()
    existing_pythonpath = env.get("PYTHONPATH", "")
    runtime_root = PROJECT_ROOT / ".opencode" / "knowledge-stack"
    env["PYTHONPATH"] = str(runtime_root) + (os.pathsep + existing_pythonpath if existing_pythonpath else "")

    run([str(python), "-m", "pip", "install", "--upgrade", "pip"], env=env)
    run([str(python), "-m", "pip", "install", "-r", str(REQUIREMENTS)], env=env)

    (PROJECT_ROOT / ".local").mkdir(exist_ok=True)
    for folder in ("architecture", "decisions", "apis", "runbooks"):
        (PROJECT_ROOT / "knowledge" / folder).mkdir(parents=True, exist_ok=True)

    env_file = PROJECT_ROOT / ".env.knowledge-stack"
    if not env_file.exists():
        shutil.copy2(KIT_ROOT / ".env.example", env_file)

    if not (runtime_root / "vector_memory" / "__init__.py").is_file():
        print(f"ERRO: runtime não foi instalado em {runtime_root}. Execute install_project_payload.py primeiro.", file=sys.stderr)
        return 2

    checks = [
        "import mcp",
        "import numpy",
        "import sentence_transformers",
        "import sqlite_vector.binaries",
        "import vector_memory",
    ]
    run([str(python), "-c", "; ".join(checks)], env=env)
    print("Bootstrap local concluído. O modelo E5 será baixado no primeiro uso de index/search.")
    print(f"Projeto: {PROJECT_ROOT}")
    print(f"Runtime do projeto: {runtime_root}")
    print(f"Configuração dedicada: {env_file}")
    print(f"Python do ambiente: {python}")
    print(f"Sistema: {platform.platform()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
