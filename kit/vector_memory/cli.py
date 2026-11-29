from __future__ import annotations

import argparse
import json
from pathlib import Path

from .db import connect, fts_integrity, optimize_database, rebuild_fts
from .indexer import index_path
from .search import memory_stats, search_memory
from .settings import load_settings


def _log_path() -> Path:
    return load_settings().db_path.parent / "retrieval-log.jsonl"


def _read_entries() -> list[dict]:
    path = _log_path()
    if not path.exists():
        return []
    entries: list[dict] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries


def _log_summary() -> dict:
    entries = _read_entries()
    if not entries:
        return {"entries": 0, "hint": "nenhuma busca registrada ainda"}
    latencies = sorted(float(item.get("latency_ms", 0.0)) for item in entries)
    returned = [int(item.get("returned", 0)) for item in entries]
    sources: dict[str, int] = {}
    for item in entries:
        for source in item.get("sources", []):
            sources[source] = sources.get(source, 0) + 1
    return {
        "entries": len(entries),
        "first": entries[0].get("ts"),
        "last": entries[-1].get("ts"),
        "latency_ms_p50": latencies[len(latencies) // 2],
        "latency_ms_p95": latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))],
        "avg_returned": round(sum(returned) / len(returned), 2),
        "empty_results": sum(1 for value in returned if value == 0),
        "top_sources": sorted(sources.items(), key=lambda item: item[1], reverse=True)[:5],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Memória vetorial local do projeto")
    sub = parser.add_subparsers(dest="command", required=True)

    index_parser = sub.add_parser("index", help="Indexa documentos dentro de knowledge/")
    index_parser.add_argument("path", nargs="?", default=".")
    index_parser.add_argument("--no-recursive", action="store_true")
    index_parser.add_argument(
        "--prune", action="store_true",
        help="Remove do índice documentos ausentes; permitido somente ao sincronizar knowledge/ inteira.",
    )

    search_parser = sub.add_parser("search", help="Pesquisa a memória semântica e lexical")
    search_parser.add_argument("query")
    search_parser.add_argument(
        "--top-k",
        type=int,
        default=None,
        help="Quantidade de trechos (1-8). Sem flag, usa VECTOR_MEMORY_DEFAULT_TOP_K.",
    )

    repair_parser = sub.add_parser("repair", help="Verifica o FTS5 e reconstrói se estiver inconsistente")
    repair_parser.add_argument(
        "--force", action="store_true", help="Reconstrói mesmo quando o integrity-check passa."
    )

    optimize_parser = sub.add_parser("optimize", help="Compacta o FTS5 e atualiza estatísticas do SQLite")
    optimize_parser.add_argument(
        "--vacuum", action="store_true", help="Também recupera espaço livre no arquivo do banco."
    )

    log_parser = sub.add_parser("log", help="Mostra o log de recuperações")
    log_parser.add_argument("--last", type=int, default=10, help="Últimas N entradas (padrão 10).")
    log_parser.add_argument("--stats", action="store_true", help="Resumo agregado em vez das entradas.")

    sub.add_parser("stats", help="Exibe estatísticas do banco")

    args = parser.parse_args()
    if args.command == "index":
        result = index_path(
            args.path,
            recursive=not args.no_recursive,
            prune=args.prune,
        )
    elif args.command == "search":
        result = search_memory(args.query, top_k=args.top_k)
    elif args.command == "repair":
        conn = connect()
        try:
            status = fts_integrity(conn)
            if status == "ok" and not args.force:
                result = {"fts": "ok", "rebuilt": False}
            else:
                rebuild_fts(conn)
                result = {"fts": status, "rebuilt": True}
        finally:
            conn.close()
    elif args.command == "optimize":
        settings = load_settings()
        before = settings.db_path.stat().st_size if settings.db_path.exists() else 0
        conn = connect()
        try:
            optimize_database(conn, vacuum=args.vacuum)
        finally:
            conn.close()
        after = settings.db_path.stat().st_size if settings.db_path.exists() else 0
        result = {"bytes_before": before, "bytes_after": after, "vacuum": args.vacuum}
    elif args.command == "log":
        result = _log_summary() if args.stats else _read_entries()[-args.last :]
    else:
        result = memory_stats()
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
