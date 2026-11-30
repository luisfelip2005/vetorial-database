from __future__ import annotations

import sys

from vector_memory.search import memory_health


def main() -> int:
    health = memory_health()
    print("SQLite-Vector:", health["vector_version"])
    print("Backend SIMD:", health["vector_backend"])
    print("Banco:", health["database_file"])
    print("Dimensão configurada:", health["embedding_dimension"])
    print("Modelo configurado:", health["configured_model"])
    print("Modelo quente:", "sim" if health["model_ready"] else "não")
    print("Documentos:", health["documents"])
    print("Chunks:", health["chunks"])
    print("Tokens no corpus:", health["corpus_tokens"])
    print("Modelos no índice:", ", ".join(health["embedding_models"]) or "(nenhum)")
    print("Chunking no índice:", ", ".join(health["chunking_versions"]) or "(nenhum)")
    print("Chunking atual:", health["current_chunking_version"])
    print("Última indexação:", health["last_indexed_at"] or "(nenhuma)")
    print("Integridade SQLite:", health["integrity"])
    print("Integridade FTS5:", health["fts"])
    print("fts_ready:", health["fts_ready"] or "(ausente)")
    print("quantization_ready:", health["quantization_ready"] or "(não gerada)")

    problems = list(health["problems"])
    if problems:
        print("\nProblemas encontrados:")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print("\nAmbiente consistente.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
