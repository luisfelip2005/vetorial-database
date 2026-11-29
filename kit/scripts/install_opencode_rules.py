from __future__ import annotations

import argparse
import os
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GLOBAL_START = "<!-- BEGIN OPENCODE KNOWLEDGE STACK -->"
GLOBAL_END = "<!-- END OPENCODE KNOWLEDGE STACK -->"
PROJECT_START = "<!-- BEGIN OPENCODE KNOWLEDGE STACK PROJECT -->"
PROJECT_END = "<!-- END OPENCODE KNOWLEDGE STACK PROJECT -->"


def backup(path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = path.with_name(f"{path.name}.backup-{stamp}")
    shutil.copy2(path, target)
    return target


def merge_block(target: Path, block_file: Path, start: str, end: str, dry_run: bool) -> str:
    block = block_file.read_text(encoding="utf-8").strip()
    original = target.read_text(encoding="utf-8") if target.exists() else ""
    has_start, has_end = start in original, end in original
    if has_start != has_end:
        raise RuntimeError(f"Marcadores incompletos em {target}; nenhum conteúdo foi alterado.")

    if has_start:
        before, rest = original.split(start, 1)
        _, after = rest.split(end, 1)
        updated = before.rstrip() + "\n\n" + block + "\n" + after.lstrip("\n")
    else:
        updated = original.rstrip()
        if updated:
            updated += "\n\n"
        updated += block + "\n"

    if updated == original:
        return f"OK (já atualizado): {target}"
    if dry_run:
        return f"DRY-RUN: mesclaria {target}"

    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        saved = backup(target)
        message = f"backup={saved}"
    else:
        message = "novo arquivo"
    target.write_text(updated, encoding="utf-8")
    return f"Atualizado: {target} ({message})"


def copy_managed_tree(
    source: Path, destination: Path, dry_run: bool, replace_conflicts: bool = False
) -> list[str]:
    messages: list[str] = []
    if not source.exists():
        return messages
    for file in sorted(source.rglob("*")):
        if not file.is_file():
            continue
        relative = file.relative_to(source)
        target = destination / relative
        if target.exists():
            try:
                same = target.read_bytes() == file.read_bytes()
            except OSError:
                same = False
            if same:
                messages.append(f"OK (já instalado): {target}")
                continue
            if not replace_conflicts:
                messages.append(
                    f"CONFLITO (preservado, revisar manualmente): {target}; fonte do kit: {file}"
                )
                continue
            if dry_run:
                messages.append(f"DRY-RUN: substituiria {target} (backup antes da troca)")
                continue
            saved = backup(target)
            shutil.copy2(file, target)
            messages.append(f"Atualizado: {target} (backup={saved})")
            continue
        if dry_run:
            messages.append(f"DRY-RUN: copiaria {file} -> {target}")
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(file, target)
        messages.append(f"Instalado: {target}")
    return messages


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Instala agentes/skills/comandos sem sobrescrever arquivos do usuário e mescla instruções AGENTS."
    )
    parser.add_argument("--dry-run", action="store_true", help="Mostra alterações sem gravar arquivos.")
    parser.add_argument("--no-project", action="store_true", help="Não altera AGENTS.md do projeto atual.")
    parser.add_argument(
        "--replace-conflicts", action="store_true",
        help="Substitui arquivos globais homônimos após backup timestamped; use somente após revisar conflitos.",
    )
    args = parser.parse_args()

    explicit_opencode_dir = os.environ.get("OPENCODE_CONFIG_DIR")
    if explicit_opencode_dir:
        opencode = Path(explicit_opencode_dir).expanduser()
    elif os.environ.get("XDG_CONFIG_HOME"):
        opencode = Path(os.environ["XDG_CONFIG_HOME"]).expanduser() / "opencode"
    elif os.name == "nt":
        appdata = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        opencode = appdata / "opencode"
    else:
        opencode = Path.home() / ".config" / "opencode"
    actions: list[str] = []

    mappings = [
        (ROOT / ".opencode" / "agents", opencode / "agents"),
        (ROOT / ".opencode" / "skills", opencode / "skills"),
        (ROOT / ".opencode" / "commands", opencode / "commands"),
    ]
    for source, target in mappings:
        actions.extend(copy_managed_tree(source, target, args.dry_run, args.replace_conflicts))

    actions.append(
        merge_block(
            opencode / "AGENTS.md",
            ROOT / "templates" / "GLOBAL_AGENTS.block.md",
            GLOBAL_START,
            GLOBAL_END,
            args.dry_run,
        )
    )
    if not args.no_project:
        actions.append(
            merge_block(
                Path.cwd() / "AGENTS.md",
                ROOT / "templates" / "PROJECT_AGENTS.block.md",
                PROJECT_START,
                PROJECT_END,
                args.dry_run,
            )
        )

    print("\n".join(actions))
    conflicts = sum("CONFLITO" in item for item in actions)
    if conflicts:
        print(f"\nAtenção: {conflicts} arquivo(s) existente(s) foram preservados; compare e mescle manualmente.")
    print("\nNão foi alterado opencode.json/jsonc nem o roteamento de provedores.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
