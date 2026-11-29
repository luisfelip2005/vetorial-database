from __future__ import annotations

import sys

from vector_memory.db import connect, fts_integrity
from vector_memory.settings import load_settings


def main() -> int:
    settings = load_settings()
    conn = connect()
    problems: list[str] = []
    try:
        version = conn.execute("SELECT vector_version()").fetchone()[0]
        backend = conn.execute("SELECT vector_backend()").fetchone()[0]
        documents = conn.execute("SELECT COUNT(*) FROM memory_documents").fetchone()[0]
        chunks = conn.execute("SELECT COUNT(*) FROM memory_chunks").fetchone()[0]
        models = [
            row[0]
            for row in conn.execute(
                "SELECT DISTINCT embedding_model FROM memory_chunks ORDER BY embedding_model"
            ).fetchall()
        ]
        metadata = {
            row[0]: row[1] for row in conn.execute("SELECT key, value FROM memory_metadata")
        }
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fts = fts_integrity(conn)

        print("SQLite-Vector:", version)
        print("Backend SIMD:", backend)
        print("Banco:", settings.db_path)
        print("Dimensão configurada:", settings.dimension)
        print("Documentos:", documents)
        print("Chunks:", chunks)
        print("Modelos no índice:", ", ".join(models) or "(nenhum)")
        print("Integridade SQLite:", integrity)
        print("Integridade FTS5:", fts)
        print("fts_ready:", metadata.get("fts_ready", "(ausente)"))
        print("quantization_ready:", metadata.get("quantization_ready", "(não gerada)"))

        if integrity != "ok":
            problems.append(f"PRAGMA integrity_check retornou: {integrity}")
        if fts != "ok":
            problems.append(f"FTS5 inconsistente: {fts}. Rode: python -m vector_memory.cli repair")
        if metadata.get("fts_ready") != "true":
            problems.append("Marcador fts_ready ausente; o FTS5 reconstrói a cada conexão.")
        if models and settings.model_name not in models:
            problems.append(
                f"Índice gerado com {models} mas VECTOR_MEMORY_MODEL={settings.model_name}. "
                "Reindexe do zero antes de buscar."
            )
    finally:
        conn.close()

    if problems:
        print("\nProblemas encontrados:")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print("\nAmbiente consistente.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
