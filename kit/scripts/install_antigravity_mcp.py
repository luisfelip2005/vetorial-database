from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

SERVER_NAME = "project_memory"
TOOLS = [
    "memory_search",
    "memory_get",
    "memory_index",
    "memory_health",
    "memory_warmup",
    "memory_stats",
]
GLOBAL_RELATIVE = Path(".gemini") / "config" / "mcp_config.json"


def home_dir() -> Path:
    return Path(os.environ.get("USERPROFILE") or Path.home()).expanduser()


def default_project_root() -> Path:
    return home_dir() / "knowledge"


def default_config_path(scope: str, project_root: Path) -> Path:
    if scope == "workspace":
        return project_root / ".agents" / "mcp_config.json"
    return home_dir() / GLOBAL_RELATIVE


def venv_python(project_root: Path) -> Path:
    if os.name == "nt":
        return project_root / ".venv" / "Scripts" / "python.exe"
    return project_root / ".venv" / "bin" / "python"


def build_entry(project_root: Path) -> dict:
    launcher = project_root / "bin" / "mcp_entry.py"
    args = [str(launcher)] if launcher.is_file() else ["-m", "vector_memory.mcp_server"]
    return {
        "command": str(venv_python(project_root)),
        "args": args,
        "cwd": str(project_root),
        "env": {"PYTHONPATH": str(project_root / ".opencode" / "knowledge-stack")},
        "timeoutSeconds": 600,
        "enabledTools": TOOLS,
    }


def backup(path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = path.with_name(f"{path.name}.backup-{stamp}")
    shutil.copy2(path, target)
    return target


def load_config(path: Path) -> dict:
    if not path.exists():
        return {"mcpServers": {}}
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SystemExit(f"Não foi possível ler {path}: {exc}") from exc
    if not raw.strip():
        return {"mcpServers": {}}
    try:
        config = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SystemExit(
            f"ABORTADO: {path} não é JSON válido ({exc}). Nada foi alterado."
        ) from exc
    if not isinstance(config, dict):
        raise SystemExit(f"ABORTADO: {path} não contém um objeto JSON. Nada foi alterado.")
    servers = config.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        raise SystemExit("ABORTADO: 'mcpServers' não é um objeto. Nada foi alterado.")
    return config


def write_config(path: Path, config: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def print_notes(scope: str, path: Path) -> None:
    print(f"Config: {path}")
    print(f"Escopo: {scope}")
    print(f"Ferramentas liberadas: {', '.join(TOOLS)}")
    print("Permissões do Antigravity continuam em Ask para MCP por padrão.")
    if scope == "workspace":
        print("Adicione '.agents/mcp_config.json' ao .gitignore; ele guarda apenas caminhos locais.")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Registra o MCP project_memory no Antigravity, com backup e merge seguro."
    )
    parser.add_argument(
        "--project-root",
        default=str(default_project_root()),
        help="Raiz do projeto instalado (padrão: %%USERPROFILE%%\\knowledge).",
    )
    parser.add_argument(
        "--scope",
        choices=("workspace", "global"),
        default="workspace",
        help="workspace grava em <projeto>/.agents/mcp_config.json; global grava em ~/.gemini/config/mcp_config.json.",
    )
    parser.add_argument("--config", help="Caminho explícito do mcp_config.json (sobrepõe o escopo).")
    parser.add_argument("--replace", action="store_true", help="Substitui uma entrada existente diferente.")
    parser.add_argument("--remove", action="store_true", help="Remove a entrada project_memory.")
    parser.add_argument("--dry-run", action="store_true", help="Mostra o resultado sem escrever.")
    args = parser.parse_args()

    project_root = Path(args.project_root).expanduser().resolve()
    path = Path(args.config).expanduser().resolve() if args.config else default_config_path(
        args.scope, project_root
    )

    if not project_root.is_dir():
        raise SystemExit(f"Raiz do projeto não encontrada: {project_root}")
    python = venv_python(project_root)
    runtime = project_root / ".opencode" / "knowledge-stack"
    if not python.is_file():
        raise SystemExit(f"Python do venv não encontrado: {python}")
    if not (runtime / "vector_memory" / "mcp_server.py").is_file():
        raise SystemExit(f"Runtime não encontrado em {runtime}; rode install_project_payload.py antes.")

    config = load_config(path)
    servers = config["mcpServers"]

    if args.remove:
        if SERVER_NAME not in servers:
            print(f"{SERVER_NAME} não está em {path}; nada a remover.")
            return 0
        if args.dry_run:
            print(f"DRY-RUN: removeria {SERVER_NAME} de {path}")
            return 0
        saved = backup(path)
        servers.pop(SERVER_NAME)
        write_config(path, config)
        print(f"Removido: {SERVER_NAME}")
        print(f"Backup: {saved}")
        return 0

    entry = build_entry(project_root)
    current = servers.get(SERVER_NAME)
    if current is not None and current != entry and not args.replace:
        raise SystemExit(
            f"ABORTADO: {SERVER_NAME} já existe diferente em {path}. "
            "Revise com --dry-run e use --replace para atualizar."
        )
    if current == entry:
        print(f"OK: {SERVER_NAME} já está atualizado em {path}")
        print_notes(args.scope, path)
        return 0

    if args.dry_run:
        servers[SERVER_NAME] = entry
        print(json.dumps(config, indent=2, ensure_ascii=False))
        print_notes(args.scope, path)
        return 0

    saved = None
    if path.exists():
        saved = backup(path)
    servers[SERVER_NAME] = entry
    write_config(path, config)
    print(f"Atualizado: {path}")
    if saved is not None:
        print(f"Backup: {saved}")
    print_notes(args.scope, path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
