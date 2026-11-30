from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[1]
VENDOR = KIT_ROOT / "templates" / "caveman"
SKILLS = ("caveman", "ultracave", "megacave")


def home_dir() -> Path:
    return Path(os.environ.get("USERPROFILE") or Path.home()).expanduser()


def backup(path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = path.with_name(f"{path.name}.backup-{stamp}")
    shutil.copy2(path, target)
    return target


def load_checksums() -> dict[str, str]:
    checksum_file = VENDOR / "skills.sha256"
    if not checksum_file.is_file():
        raise SystemExit(f"Checksums não encontrados: {checksum_file}")
    expected: dict[str, str] = {}
    for line in checksum_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        digest, _, relative = line.partition(" ")
        expected[relative.strip()] = digest
    return expected


def verify_sources(expected: dict[str, str]) -> dict[str, Path]:
    sources: dict[str, Path] = {}
    for name in SKILLS:
        relative = f"{name}/SKILL.md"
        source = VENDOR / "skills" / relative
        if not source.is_file():
            raise SystemExit(f"Skill vendorizada ausente: {source}")
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        if expected.get(relative) != digest:
            raise SystemExit(
                f"ABORTADO: checksum divergente para {relative}.\n"
                f"esperado={expected.get(relative)} obtido={digest}"
            )
        sources[name] = source
    return sources


def destination_root(scope: str, project_root: Path) -> Path:
    if scope == "project":
        return project_root / ".agents" / "skills"
    return home_dir() / ".gemini" / "config" / "skills"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Instala apenas as skills de estilo do Caveman, vendorizadas e verificadas."
    )
    parser.add_argument(
        "--project-root",
        default=str(home_dir() / "knowledge"),
        help="Raiz do projeto (padrão: %%USERPROFILE%%\\knowledge).",
    )
    parser.add_argument(
        "--scope",
        choices=("project", "global"),
        default="project",
        help="project grava em <projeto>/.agents/skills; global grava em ~/.gemini/config/skills.",
    )
    parser.add_argument("--remove", action="store_true", help="Remove as três skills instaladas.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    project_root = Path(args.project_root).expanduser().resolve()
    if not project_root.is_dir():
        raise SystemExit(f"Raiz do projeto não encontrada: {project_root}")
    target_root = destination_root(args.scope, project_root)

    if shutil.which("caveman"):
        print("AVISO: existe um binário 'caveman' no PATH. Este setup não instala roteamento; "
              "não execute 'caveman enable'.", file=sys.stderr)

    if args.remove:
        removed = 0
        for name in SKILLS:
            target = target_root / name
            if target.exists():
                if args.dry_run:
                    print(f"DRY-RUN: removeria {target}")
                else:
                    shutil.rmtree(target)
                    print(f"Removido: {target}")
                removed += 1
        if removed == 0:
            print(f"Nada para remover em {target_root}")
        return 0

    expected = load_checksums()
    sources = verify_sources(expected)

    messages: list[str] = []
    for name in SKILLS:
        dest = target_root / name / "SKILL.md"
        source = sources[name]
        if dest.exists():
            if dest.read_bytes() == source.read_bytes():
                messages.append(f"OK: {dest} já atualizado")
                continue
            if args.dry_run:
                messages.append(f"DRY-RUN: substituiria {dest} com backup")
                continue
            saved = backup(dest)
            shutil.copy2(source, dest)
            messages.append(f"Atualizado: {dest} (backup={saved})")
            continue
        if args.dry_run:
            messages.append(f"DRY-RUN: copiaria {source} -> {dest}")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, dest)
        messages.append(f"Copiado: {dest}")

    for message in messages:
        print(message)
    print("Caveman instalado como skills de estilo: sem plugin, sem hooks, sem roteamento,")
    print("sem gateway, sem caveman-compress e sem skills de nuvem. Ativação manual por skill.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
