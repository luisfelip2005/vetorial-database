from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from vector_memory.settings import load_settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Backup íntegro do banco vetorial")
    parser.add_argument(
        "--keep",
        type=int,
        default=0,
        help="Mantém apenas os N backups mais recentes (0 = mantém todos).",
    )
    args = parser.parse_args()

    settings = load_settings()
    if not settings.db_path.exists():
        raise SystemExit(f"Banco ainda não existe: {settings.db_path}")

    backup_dir = settings.db_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    try:
        backup_dir.chmod(0o700)
    except OSError:
        pass  # Windows/FAT sem suporte a POSIX; segue sem endurecer
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    destination = backup_dir / f"vector-memory-{stamp}.db"

    source = sqlite3.connect(settings.db_path)
    target = sqlite3.connect(destination)
    try:
        source.backup(target)
        check = target.execute("PRAGMA integrity_check").fetchone()[0]
        if check != "ok":
            destination.unlink(missing_ok=True)
            raise RuntimeError(f"Backup falhou na verificação de integridade: {check}")
    finally:
        target.close()
        source.close()
    try:
        destination.chmod(0o600)
    except OSError:
        pass  # Windows/FAT sem suporte a POSIX; segue sem endurecer
    print(f"Backup íntegro criado: {destination}")

    if args.keep > 0:
        backups = sorted(backup_dir.glob("vector-memory-*.db"))
        # A ordenação por nome carrega o timestamp UTC, então os antigos ficam primeiro.
        for old in backups[: -args.keep]:
            old.unlink(missing_ok=True)
            print(f"Removido backup antigo: {old}")


if __name__ == "__main__":
    main()
