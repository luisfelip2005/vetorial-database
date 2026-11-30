from __future__ import annotations

import importlib.resources
import sqlite3
from pathlib import Path

from .settings import load_settings


def _load_vector_extension(conn: sqlite3.Connection) -> None:
    """Load only the native extension shipped by the pinned sqliteai-vector wheel."""
    try:
        extension_path = importlib.resources.files("sqlite_vector.binaries") / "vector"
    except (ModuleNotFoundError, TypeError) as exc:
        raise RuntimeError(
            "SQLite-Vector não foi encontrado. Execute o bootstrap local e confira "
            "se o wheel sqliteai-vector é compatível com seu sistema."
        ) from exc

    conn.enable_load_extension(True)
    try:
        conn.load_extension(str(extension_path))
    finally:
        conn.enable_load_extension(False)


def _create_schema(conn: sqlite3.Connection) -> None:
    schema_path = Path(__file__).resolve().parent.parent / "schema.sql"
    if not schema_path.is_file():
        raise RuntimeError(f"Schema não encontrado: {schema_path}")
    conn.executescript(schema_path.read_text(encoding="utf-8"))

    # Bancos criados antes de v6 ganham as colunas sem perder dados. O bump de
    # chunking_version força a reindexação dos documentos na próxima indexação.
    columns = {
        row[1] for row in conn.execute("PRAGMA table_info(memory_chunks)").fetchall()
    }
    for name in ("start_line", "end_line"):
        if name not in columns:
            conn.execute(f"ALTER TABLE memory_chunks ADD COLUMN {name} INTEGER")
    conn.commit()

    # External-content FTS5 precisa de rebuild na primeira instalação ou atualização.
    ready = conn.execute(
        "SELECT value FROM memory_metadata WHERE key = 'fts_ready'"
    ).fetchone()
    if not ready:
        conn.execute("INSERT INTO memory_chunks_fts(memory_chunks_fts) VALUES ('rebuild')")
        conn.execute(
            "INSERT INTO memory_metadata(key, value) VALUES ('fts_ready', 'true')"
        )
        # Sem commit explícito o marcador se perde no close() e o rebuild roda em toda conexão.
        conn.commit()


def connect() -> sqlite3.Connection:
    settings = load_settings()
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        settings.db_path.parent.chmod(0o700)
    except OSError:
        pass  # filesystem sem suporte a POSIX (ex.: FAT); segue sem endurecer

    conn = sqlite3.connect(settings.db_path, timeout=20.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 20000")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")

    try:
        _load_vector_extension(conn)
        _create_schema(conn)
        # vector_init é obrigatório em cada conexão que faz operações vetoriais.
        conn.execute(
            "SELECT vector_init('memory_chunks', 'embedding', ?)",
            (f"dimension={settings.dimension},type=FLOAT32,distance=COSINE,normalized=1",),
        )
        # Conteúdo de knowledge/ pode ser interno: banco e sidecars ficam só para o dono.
        for suffix in ("", "-wal", "-shm"):
            target = Path(str(settings.db_path) + suffix)
            if target.exists():
                try:
                    target.chmod(0o600)
                except OSError:
                    pass
        return conn
    except Exception:
        conn.close()
        raise


def fts_integrity(conn: sqlite3.Connection) -> str:
    """Retorna 'ok' ou a mensagem de erro do integrity-check do FTS5."""
    try:
        conn.execute("INSERT INTO memory_chunks_fts(memory_chunks_fts) VALUES ('integrity-check')")
        return "ok"
    except Exception as exc:  # noqa: BLE001 - a mensagem do SQLite é o diagnóstico
        return str(exc)


def rebuild_fts(conn: sqlite3.Connection) -> None:
    """Reconstrói o índice FTS5 a partir de memory_chunks e persiste o marcador."""
    conn.execute("INSERT INTO memory_chunks_fts(memory_chunks_fts) VALUES ('rebuild')")
    conn.execute(
        "INSERT INTO memory_metadata(key, value) VALUES ('fts_ready', 'true') "
        "ON CONFLICT(key) DO UPDATE SET value = 'true'"
    )
    conn.commit()


def optimize_database(conn: sqlite3.Connection, vacuum: bool = False) -> None:
    """Compacta o índice FTS5 e atualiza estatísticas do planejador de consultas."""
    conn.execute("INSERT INTO memory_chunks_fts(memory_chunks_fts) VALUES ('optimize')")
    conn.commit()
    conn.execute("PRAGMA optimize")
    if vacuum:
        # VACUUM não pode rodar dentro de transação; o commit acima já fechou a anterior.
        conn.execute("VACUUM")
