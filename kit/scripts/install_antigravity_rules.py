from __future__ import annotations

import argparse
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = KIT_ROOT / "templates" / "antigravity"
BLOCK = TEMPLATES / "AGENTS.block.md"
MARKER_START = "<!-- BEGIN KNOWLEDGE STACK ANTIGRAVITY -->"
MARKER_END = "<!-- END KNOWLEDGE STACK ANTIGRAVITY -->"


def home_dir() -> Path:
    return Path(os.environ.get("USERPROFILE") or Path.home()).expanduser()


def backup(path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = path.with_name(f"{path.name}.backup-{stamp}")
    shutil.copy2(path, target)
    return target


def merge_agents(target: Path, body: str, dry_run: bool) -> list[str]:
    messages: list[str] = []
    original = target.read_text(encoding="utf-8") if target.exists() else ""
    block = f"{MARKER_START}\n{body.strip()}\n{MARKER_END}"
    has_start, has_end = MARKER_START in original, MARKER_END in original
    if has_start != has_end:
        raise SystemExit(f"ABORTADO: marcadores incompletos em {target}. Nada foi alterado.")

    if has_start:
        before, tail = original.split(MARKER_START, 1)
        _, after = tail.split(MARKER_END, 1)
        updated = before.rstrip() + "\n\n" + block + "\n" + after.lstrip("\n")
    else:
        updated = original.rstrip()
        if updated:
            updated += "\n\n"
        updated += block + "\n"

    if updated == original:
        messages.append(f"OK: {target} já atualizado")
        return messages
    if dry_run:
        messages.append(f"DRY-RUN: mesclaria regras em {target}")
        return messages
    target.parent.mkdir(parents=True, exist_ok=True)
    saved = backup(target) if target.exists() else None
    target.write_text(updated, encoding="utf-8")
    messages.append(f"Atualizado: {target}" + (f" (backup={saved})" if saved else " (arquivo novo)"))
    return messages


def copy_tree(source_root: Path, target_root: Path, dry_run: bool, replace: bool) -> list[str]:
    messages: list[str] = []
    for src in sorted(source_root.rglob("*")):
        if not src.is_file():
            continue
        dest = target_root / src.relative_to(source_root)
        if dest.exists():
            if dest.read_bytes() == src.read_bytes():
                messages.append(f"OK: {dest} já atualizado")
                continue
            if not replace:
                messages.append(f"CONFLITO PRESERVADO: {dest}; fonte={src}")
                continue
            if dry_run:
                messages.append(f"DRY-RUN: substituiria {dest} com backup")
                continue
            saved = backup(dest)
            shutil.copy2(src, dest)
            messages.append(f"Atualizado: {dest} (backup={saved})")
            continue
        if dry_run:
            messages.append(f"DRY-RUN: copiaria {src} -> {dest}")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        messages.append(f"Copiado: {dest}")
    return messages


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Instala regras AGENTS.md e skill do Antigravity na raiz do projeto."
    )
    parser.add_argument(
        "--project-root",
        default=str(home_dir() / "knowledge"),
        help="Raiz do projeto (padrão: %%USERPROFILE%%\\knowledge).",
    )
    parser.add_argument("--replace", action="store_true", help="Substitui skill existente após backup.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    project_root = Path(args.project_root).expanduser().resolve()
    if not project_root.is_dir():
        raise SystemExit(f"Raiz do projeto não encontrada: {project_root}")
    if not BLOCK.is_file():
        raise SystemExit(f"Template não encontrado: {BLOCK}")

    body = BLOCK.read_text(encoding="utf-8")
    messages: list[str] = []
    messages += merge_agents(project_root / "AGENTS.md", body, args.dry_run)
    messages += copy_tree(
        TEMPLATES / "skills",
        project_root / ".agents" / "skills",
        args.dry_run,
        args.replace,
    )
    # Arquivos owned (graphify): substituem a versão upstream com backup, sempre.
    for src in (
        TEMPLATES / "skills" / "graphify" / "SKILL.md",
        TEMPLATES / "rules" / "graphify.md",
        TEMPLATES / "workflows" / "graphify.md",
    ):
        relative = src.relative_to(TEMPLATES)
        dest = project_root / ".agents" / relative
        if dest.exists() and dest.read_bytes() == src.read_bytes():
            messages.append(f"OK: {dest} já atualizado")
            continue
        if args.dry_run:
            messages.append(f"DRY-RUN: substituiria {dest} com backup")
            continue
        saved = backup(dest) if dest.exists() else None
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        messages.append(
            f"Atualizado: {dest}" + (f" (backup={saved})" if saved else " (arquivo novo)")
        )
    for message in messages:
        print(message)
    return 0


if __name__ == "__main__":
    sys.exit(main())
