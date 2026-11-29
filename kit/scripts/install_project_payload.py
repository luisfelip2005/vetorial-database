from __future__ import annotations

import argparse
import shutil
from datetime import datetime
from pathlib import Path

KIT_ROOT = Path(__file__).resolve().parents[1]
MARKER_START = "# BEGIN OPENCODE KNOWLEDGE STACK IGNORE"
MARKER_END = "# END OPENCODE KNOWLEDGE STACK IGNORE"


def backup(path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = path.with_name(f"{path.name}.backup-{stamp}")
    shutil.copy2(path, target)
    return target


def merge_block(target: Path, block: str, dry_run: bool) -> str:
    original = target.read_text(encoding="utf-8") if target.exists() else ""
    has_start, has_end = MARKER_START in original, MARKER_END in original
    if has_start != has_end:
        raise RuntimeError(f"Marcadores incompletos em {target}; nada foi alterado.")
    if has_start:
        before, tail = original.split(MARKER_START, 1)
        _, after = tail.split(MARKER_END, 1)
        updated = before.rstrip() + "\n\n" + block.strip() + "\n" + after.lstrip("\n")
    else:
        updated = original.rstrip()
        if updated:
            updated += "\n\n"
        updated += block.strip() + "\n"
    if updated == original:
        return f"OK: {target} já atualizado"
    if dry_run:
        return f"DRY-RUN: mesclaria regras em {target}"
    target.parent.mkdir(parents=True, exist_ok=True)
    saved = backup(target) if target.exists() else None
    target.write_text(updated, encoding="utf-8")
    return f"Atualizado: {target}" + (f" (backup={saved})" if saved else " (arquivo novo)")


def copy_tree(source: Path, target: Path, dry_run: bool, replace: bool) -> list[str]:
    messages: list[str] = []
    for src in sorted(source.rglob("*")):
        if not src.is_file():
            continue
        relative = src.relative_to(source)
        if "__pycache__" in relative.parts or ".pytest_cache" in relative.parts or src.suffix in {".pyc", ".pyo"}:
            continue
        dest = target / relative
        if dest.exists():
            if dest.read_bytes() == src.read_bytes():
                messages.append(f"OK: {dest} já atualizado")
                continue
            if not replace:
                messages.append(f"CONFLITO PRESERVADO: {dest}; fonte do kit={src}")
                continue
            if dry_run:
                messages.append(f"DRY-RUN: substituiria {dest} com backup")
                continue
            saved = backup(dest)
            dest.parent.mkdir(parents=True, exist_ok=True)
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
        description="Instala runtime isolado da memória vetorial dentro do .opencode do projeto."
    )
    parser.add_argument("--target", default=".", help="Raiz do projeto OpenCode (padrão: diretório atual).")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--replace-conflicts", action="store_true", help="Substitui somente após backup timestamped.")
    args = parser.parse_args()

    target_root = Path(args.target).expanduser().resolve()
    if target_root == KIT_ROOT or KIT_ROOT in target_root.parents:
        raise SystemExit("O alvo não pode ser a própria pasta do kit; informe a raiz do projeto.")

    runtime_dir = target_root / ".opencode" / "knowledge-stack"
    messages = copy_tree(KIT_ROOT / "vector_memory", runtime_dir / "vector_memory", args.dry_run, args.replace_conflicts)

    schema_target = runtime_dir / "schema.sql"
    if schema_target.exists() and schema_target.read_bytes() != (KIT_ROOT / "schema.sql").read_bytes():
        if args.replace_conflicts:
            if args.dry_run:
                messages.append(f"DRY-RUN: substituiria {schema_target} com backup")
            else:
                saved = backup(schema_target)
                shutil.copy2(KIT_ROOT / "schema.sql", schema_target)
                messages.append(f"Atualizado: {schema_target} (backup={saved})")
        else:
            messages.append(f"CONFLITO PRESERVADO: {schema_target}; compare com {KIT_ROOT / 'schema.sql'}")
    elif not schema_target.exists():
        if not args.dry_run:
            schema_target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(KIT_ROOT / "schema.sql", schema_target)
        messages.append(f"{'DRY-RUN: copiaria' if args.dry_run else 'Copiado'}: {schema_target}")

    req_target = runtime_dir / "requirements.txt"
    if req_target.exists() and req_target.read_bytes() != (KIT_ROOT / "requirements.txt").read_bytes():
        if args.replace_conflicts:
            if args.dry_run:
                messages.append(f"DRY-RUN: substituiria {req_target} com backup")
            else:
                saved = backup(req_target)
                shutil.copy2(KIT_ROOT / "requirements.txt", req_target)
                messages.append(f"Atualizado: {req_target} (backup={saved})")
        else:
            messages.append(f"CONFLITO PRESERVADO: {req_target}; compare dependências manualmente")
    elif not req_target.exists():
        if not args.dry_run:
            req_target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(KIT_ROOT / "requirements.txt", req_target)
        messages.append(f"{'DRY-RUN: copiaria' if args.dry_run else 'Copiado'}: {req_target}")

    # Scripts ficam no namespace isolado; copie somente utilitários de runtime.
    scripts_target = runtime_dir / "scripts"
    runtime_scripts = ("bootstrap_local.py", "backup_db.py", "build_quantization.py", "verify_environment.py")
    for script_name in runtime_scripts:
        src = KIT_ROOT / "scripts" / script_name
        dest = scripts_target / script_name
        if dest.exists():
            if dest.read_bytes() == src.read_bytes():
                messages.append(f"OK: {dest} já atualizado")
            elif args.replace_conflicts:
                if args.dry_run:
                    messages.append(f"DRY-RUN: substituiria {dest} com backup")
                else:
                    saved = backup(dest)
                    shutil.copy2(src, dest)
                    messages.append(f"Atualizado: {dest} (backup={saved})")
            else:
                messages.append(f"CONFLITO PRESERVADO: {dest}; compare com {src}")
        else:
            if not args.dry_run:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
            messages.append(f"{'DRY-RUN: copiaria' if args.dry_run else 'Copiado'}: {dest}")

    env_runtime = runtime_dir / ".env.example"
    if not env_runtime.exists():
        if not args.dry_run:
            env_runtime.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(KIT_ROOT / ".env.example", env_runtime)
        messages.append(f"{'DRY-RUN: copiaria' if args.dry_run else 'Copiado'}: {env_runtime}")
    elif env_runtime.read_bytes() != (KIT_ROOT / ".env.example").read_bytes():
        messages.append(f"CONFLITO PRESERVADO: {env_runtime}; compare configuração de exemplo")

    # Nunca substitua o .env do usuário. Crie apenas um exemplo com nome próprio.
    env_target = target_root / ".env.knowledge-stack.example"
    if not env_target.exists():
        if not args.dry_run:
            shutil.copy2(KIT_ROOT / ".env.example", env_target)
        messages.append(f"{'DRY-RUN: criaria' if args.dry_run else 'Criado'}: {env_target}")
    else:
        messages.append(f"Preservado: {env_target}")

    for folder in ("architecture", "decisions", "apis", "runbooks"):
        directory = target_root / "knowledge" / folder
        if not directory.exists():
            if not args.dry_run:
                directory.mkdir(parents=True, exist_ok=True)
            messages.append(f"{'DRY-RUN: criaria' if args.dry_run else 'Criado'}: {directory}")

    ignores = (KIT_ROOT / "templates" / "PROJECT_IGNORE.block").read_text(encoding="utf-8")
    messages.append(merge_block(target_root / ".gitignore", ignores, args.dry_run))
    graphify = (KIT_ROOT / "templates" / "GRAPHIFYIGNORE.block").read_text(encoding="utf-8")
    messages.append(merge_block(target_root / ".graphifyignore", graphify, args.dry_run))

    print("\n".join(messages))
    conflicts = sum("CONFLITO PRESERVADO" in item for item in messages)
    if conflicts:
        print(f"\nAtenção: {conflicts} conflito(s) preservado(s). Revise antes de usar o runtime; atualize com --replace-conflicts somente após conferir.")
    print(f"\nRuntime alvo: {runtime_dir}")
    print("O arquivo .env do projeto não foi alterado.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
