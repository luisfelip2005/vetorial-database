from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from .db import connect, fts_integrity, optimize_database, rebuild_fts
from .embeddings import warmup_model
from .indexer import index_path
from .search import get_memory, memory_health, memory_stats, search_memory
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


def _log_report() -> dict:
    entries = _read_entries()
    if not entries:
        return {"entries": 0, "hint": "nenhuma busca registrada ainda"}
    queries = [str(item.get("query", "")).strip().lower() for item in entries]
    distinct = len(set(queries))
    empty = sum(1 for item in entries if int(item.get("returned", 0)) == 0)
    tops = [float((item.get("scores") or [0])[0]) for item in entries if item.get("scores")]
    low = sum(1 for score in tops if score < 0.70)
    tokens = [
        int(item.get("returned_tokens", item.get("tokens", 0)))
        for item in entries
        if int(item.get("returned_tokens", item.get("tokens", 0))) > 0
    ]
    sources: Counter[str] = Counter()
    for item in entries:
        sources.update(item.get("sources", []))
    hints: list[str] = []
    if empty / len(entries) > 0.10:
        hints.append("Muitas buscas vazias: confira knowledge/ indexado e VECTOR_MEMORY_MIN_SCORE.")
    if tops and sum(tops) / len(tops) < 0.70:
        hints.append("Score médio do top-1 abaixo de 0,70: alinhe títulos de seção ao vocabulário das perguntas.")
    if (len(entries) - distinct) / len(entries) > 0.20:
        hints.append("Consultas repetidas acima de 20%: cache de resposta passaria a valer.")
    if not hints:
        hints.append("Sem anomalia: distribuição de score e de resultados dentro do esperado.")
    return {
        "entries": len(entries),
        "note": "métricas incluem buscas de teste executadas pela CLI",
        "distinct_queries": distinct,
        "repeated_queries": len(entries) - distinct,
        "empty_results": empty,
        "empty_rate": round(empty / len(entries), 3),
        "top1_below_070": low,
        "avg_top1_score": round(sum(tops) / len(tops), 3) if tops else None,
        "avg_tokens": round(sum(tokens) / len(tokens), 1) if tokens else 0,
        "token_samples": len(tokens),
        "saved_tokens_sum": sum(
            int(item.get("saved_tokens", 0)) for item in entries
        ),
        "saved_tokens_mean": round(
            sum(int(item.get("saved_tokens", 0)) for item in entries) / len(entries), 1
        ),
        "saved_tokens_basis": "corpus_tokens - returned_tokens por busca; não é economia única acumulada",
        "degraded_searches": sum(1 for item in entries if item.get("degraded")),
        "top_sources": sources.most_common(5),
        "hints": hints,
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
    index_parser.add_argument(
        "--dry-run", action="store_true",
        help="Mostra o que mudaria sem carregar embeddings nem escrever no banco.",
    )

    search_parser = sub.add_parser("search", help="Pesquisa a memória semântica e lexical")
    search_parser.add_argument("query")
    search_parser.add_argument(
        "--top-k",
        type=int,
        default=None,
        help="Quantidade de trechos (1-8). Sem flag, usa VECTOR_MEMORY_DEFAULT_TOP_K.",
    )
    search_parser.add_argument(
        "--mode",
        choices=("auto", "semantic", "lexical"),
        default="auto",
        help="auto usa FTS5 se o modelo ainda não estiver quente; semantic espera o modelo.",
    )
    search_parser.add_argument("--per-source", type=int, default=None, help="Máximo de trechos por documento (1-6).")
    search_parser.add_argument("--source-prefix", default=None, help="Restringe a uma pasta, ex.: architecture/.")
    search_parser.add_argument("--max-tokens", type=int, default=None, help="Orçamento total de tokens da resposta.")
    search_parser.add_argument("--max-chars", type=int, default=None, help="Teto de caracteres por trecho.")
    search_parser.add_argument("--min-score", type=float, default=None, help="Corte de score (0 desliga).")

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
    log_parser.add_argument("--report", action="store_true", help="Diagnóstico com dicas de ajuste.")

    get_parser = sub.add_parser("get", help="Expande um documento indexado a partir de um chunk")
    get_parser.add_argument("source")
    get_parser.add_argument("--chunk", type=int, default=None, help="Índice do chunk (0-based).")
    get_parser.add_argument("--neighbors", type=int, default=1, help="Chunks vizinhos (0-3).")
    get_parser.add_argument("--max-tokens", type=int, default=1200, help="Orçamento total (200-4000).")

    sub.add_parser("warmup", help="Carrega o modelo de embeddings no processo atual")
    sub.add_parser("health", help="Diagnóstico de integridade, modelo e chunking")
    sub.add_parser("stats", help="Exibe estatísticas do banco")

    args = parser.parse_args()
    if args.command == "index":
        result = index_path(
            args.path,
            recursive=not args.no_recursive,
            prune=args.prune,
            dry_run=args.dry_run,
        )
    elif args.command == "search":
        result = search_memory(
            args.query,
            top_k=args.top_k,
            max_chars=args.max_chars,
            max_tokens=args.max_tokens,
            mode=args.mode,
            per_source=args.per_source,
            source_prefix=args.source_prefix,
            min_score=args.min_score,
        )
    elif args.command == "get":
        result = get_memory(
            args.source,
            chunk_index=args.chunk,
            neighbors=args.neighbors,
            max_tokens=args.max_tokens,
        )
    elif args.command == "warmup":
        result = warmup_model()
    elif args.command == "health":
        result = memory_health()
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
        if args.report:
            result = _log_report()
        elif args.stats:
            result = _log_summary()
        else:
            result = _read_entries()[-args.last :]
    else:
        result = memory_stats()
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
