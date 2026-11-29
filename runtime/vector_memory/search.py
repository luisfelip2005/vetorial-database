from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from .db import connect
from .embeddings import embed_query, get_model
from .settings import load_settings

# Fusão por score normalizado: com corpus pequeno, a magnitude discrimina melhor
# que RRF puro (que descarta o quão perto cada candidato está).
SEM_WEIGHT = 0.7
LEX_WEIGHT = 0.3
CANDIDATE_FACTOR = 6

# Diversidade: no máximo 2 trechos por documento, sem repetir prefixo já devolvido.
MAX_PER_SOURCE = 2
DEDUPE_PREFIX = 120

# Log de recuperação em arquivo separado: busca continua sem escrever no banco.
LOG_MAX_BYTES = 5 * 1024 * 1024

# Stopwords PT/EN: em consulta curta elas dominam o BM25 por aparecerem em todo chunk.
STOPWORDS = {
    "a", "o", "as", "os", "um", "uma", "uns", "umas", "de", "do", "da", "dos", "das",
    "em", "no", "na", "nos", "nas", "por", "para", "pra", "com", "sem", "que", "qual",
    "quais", "como", "quando", "onde", "porque", "porquê", "se", "e", "ou", "mas",
    "ao", "aos", "à", "às", "pelo", "pela", "pelos", "pelas", "este", "esta", "isso",
    "esse", "essa", "aquele", "aquela", "eu", "me", "meu", "minha", "voce", "você",
    "faco", "faço", "fazer", "feito", "ser", "sou", "era", "foi", "sao", "são",
    "tem", "ter", "tenho", "ha", "há", "ja", "já", "nao", "não", "sim", "mais",
    "the", "an", "of", "to", "in", "on", "for", "with", "and", "or", "is", "are",
    "was", "were", "be", "been", "it", "this", "that", "these", "those", "what",
    "when", "where", "why", "how", "which", "do", "does", "did", "can", "should",
    "would", "could", "i", "my", "we", "our", "you", "your", "only", "just",
}


def _fts_expression(query: str) -> str:
    # Escape user input and cap terms so malformed input cannot become FTS syntax.
    terms = [
        term
        for term in re.findall(r"[\w]+", query, flags=re.UNICODE)
        if len(term) > 1 and term.lower() not in STOPWORDS
    ][:12]
    return " OR ".join(f'"{term.replace(chr(34), chr(34) * 2)}"' for term in terms)


def _fit_tokens(text: str, max_tokens: int) -> tuple[str, int]:
    """Corta o texto no orçamento de tokens do tokenizer do próprio modelo."""
    tokenizer = get_model().tokenizer
    ids = tokenizer.encode(text, add_special_tokens=False, verbose=False)
    if len(ids) <= max_tokens:
        return text, len(ids)
    return tokenizer.decode(ids[:max_tokens], skip_special_tokens=True).strip(), max_tokens


def _dedupe(ranked: list[dict], limit: int) -> list[dict]:
    """Limita trechos por documento e descarta repetição de prefixo."""
    selected: list[dict] = []
    normalized: list[str] = []
    per_source: dict[str, int] = {}
    for item in ranked:
        source = item["source_path"]
        if per_source.get(source, 0) >= MAX_PER_SOURCE:
            continue
        text = " ".join(item["content"].split())
        prefix = text[:DEDUPE_PREFIX]
        if prefix and any(prefix in previous for previous in normalized):
            continue
        selected.append(item)
        normalized.append(text)
        per_source[source] = per_source.get(source, 0) + 1
        if len(selected) == limit:
            break
    return selected


def _apply_budget(results: list[dict], budget_tokens: int, max_chars: int) -> list[dict]:
    """Preenche o orçamento com trechos inteiros; não corta chunk pela metade.

    Usa `token_count` gravado na indexação quando o texto não foi truncado por
    caracteres, evitando re-tokenizar cada chunk em toda busca.
    """
    out: list[dict] = []
    used = 0
    for item in results:
        remaining = budget_tokens - used
        if remaining < 120:
            break
        content = item["content"]
        stored = item.get("token_count")
        fits_by_chars = len(content) <= max_chars
        if fits_by_chars and isinstance(stored, int) and 0 < stored <= remaining:
            text, count = content, stored
        else:
            text, count = _fit_tokens(content[:max_chars], 4000)
            if count > remaining:
                if out:
                    break
                text, count = _fit_tokens(content[:max_chars], remaining)
        trimmed = dict(item)
        trimmed["content"] = text
        trimmed["tokens"] = count
        out.append(trimmed)
        used += count
    return out


def _log_retrieval(
    settings,
    query: str,
    top_k: int,
    results: list[dict],
    latency_ms: float,
    mode: str,
    adaptive: bool = False,
) -> None:
    """Append-only em JSONL. Falha de log nunca quebra a busca."""
    path = settings.db_path.parent / "retrieval-log.jsonl"
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "query": query[:200],
        "top_k": top_k,
        "returned": len(results),
        "sources": [item.get("source", item.get("source_path")) for item in results],
        "scores": [item.get("score") for item in results],
        "tokens": sum(int(item.get("tokens", 0)) for item in results),
        "latency_ms": round(latency_ms, 1),
        "mode": mode,
        "adaptive": adaptive,
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > LOG_MAX_BYTES:
            path.replace(path.with_name(path.name + ".1"))
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


def search_memory(
    query: str,
    top_k: int | None = None,
    max_chars: int | None = None,
) -> list[dict]:
    settings = load_settings()
    if not query.strip():
        raise ValueError("A consulta não pode estar vazia.")
    limit = max(1, min(8, top_k if top_k is not None else settings.default_top_k))
    excerpt_limit = max(250, min(1800, max_chars if max_chars is not None else settings.max_result_chars))
    # Folga para o k adaptativo: se o topo vier fraco, há candidato suficiente para 3.
    candidates = max(limit, 3) * CANDIDATE_FACTOR
    started = time.perf_counter()
    query_vector = embed_query(query)
    conn = connect()

    try:
        ready_row = conn.execute(
            "SELECT value FROM memory_metadata WHERE key = 'quantization_ready'"
        ).fetchone()
        use_quantized = bool(
            settings.approximate_search and ready_row and ready_row[0] == "true"
        )
        scan_function = "vector_quantize_scan" if use_quantized else "vector_full_scan"
        vector_rows = conn.execute(
            f"""
            SELECT c.id, c.title, c.source_path, c.content, c.chunk_index, c.content_sha256, c.token_count,
                   v.distance
            FROM {scan_function}('memory_chunks', 'embedding', ?, ?) AS v
            JOIN memory_chunks AS c ON c.id = v.rowid
            ORDER BY v.distance ASC
            """,
            (query_vector, candidates),
        ).fetchall()

        expression = _fts_expression(query)
        lexical_rows = []
        if expression:
            lexical_rows = conn.execute(
                """
                SELECT c.id, c.title, c.source_path, c.content, c.chunk_index, c.content_sha256, c.token_count,
                       bm25(memory_chunks_fts) AS rank_score
                FROM memory_chunks_fts AS f
                JOIN memory_chunks AS c ON c.id = f.rowid
                WHERE memory_chunks_fts MATCH ?
                ORDER BY rank_score ASC
                LIMIT ?
                """,
                (expression, candidates),
            ).fetchall()

        fused: dict[int, dict] = {}
        for row in vector_rows:
            item = fused.setdefault(row["id"], dict(row))
            item["vector_distance"] = float(row["distance"])
            item["matched_by"] = "vector"
        for rank, row in enumerate(lexical_rows, start=1):
            item = fused.setdefault(row["id"], dict(row))
            item["lexical_rank"] = rank
            item["bm25"] = float(row["rank_score"])
            item["matched_by"] = (
                "vector+lexical" if item.get("matched_by") == "vector" else "lexical"
            )

        for item in fused.values():
            # Cosseno entra como 1 - distância; BM25 entra saturando em 1.
            semantic = 1.0 - item.get("vector_distance", 1.0)
            lexical_raw = max(0.0, -item.get("bm25", 0.0))
            lexical = lexical_raw / (1.0 + lexical_raw)
            item["score"] = SEM_WEIGHT * semantic + LEX_WEIGHT * lexical

        ranked = sorted(fused.values(), key=lambda item: item["score"], reverse=True)
        ranked = [item for item in ranked if item["score"] >= settings.min_score]
        # k adaptativo só quando o usuário não fixou top_k: topo fraco justifica um trecho a mais.
        adaptive = bool(
            settings.adaptive_k
            and top_k is None
            and ranked
            and ranked[0]["score"] < settings.adaptive_score
            and limit < 3
        )
        effective_limit = 3 if adaptive else limit
        selected = _dedupe(ranked, effective_limit)
        results = _apply_budget(selected, settings.max_result_tokens, excerpt_limit)
        payload = [
            {
                "title": row["title"],
                "source": row["source_path"],
                "content": row["content"],
                "tokens": row["tokens"],
                "score": round(float(row["score"]), 4),
                "matched_by": row.get("matched_by"),
                "vector_distance": row.get("vector_distance"),
                "lexical_rank": row.get("lexical_rank"),
            }
            for row in results
        ]
        if settings.log_retrieval:
            _log_retrieval(
                settings,
                query,
                effective_limit,
                payload,
                (time.perf_counter() - started) * 1000,
                "approximate" if use_quantized else "exact",
                adaptive,
            )
        return payload
    finally:
        conn.close()


def memory_stats() -> dict:
    settings = load_settings()
    conn = connect()
    try:
        documents = conn.execute("SELECT COUNT(*) FROM memory_documents").fetchone()[0]
        chunks = conn.execute("SELECT COUNT(*) FROM memory_chunks").fetchone()[0]
        models = [
            row[0]
            for row in conn.execute(
                "SELECT DISTINCT embedding_model FROM memory_chunks ORDER BY embedding_model"
            ).fetchall()
        ]
        storage_paths = [
            settings.db_path,
            Path(str(settings.db_path) + "-wal"),
            Path(str(settings.db_path) + "-shm"),
        ]
        storage_bytes = sum(path.stat().st_size for path in storage_paths if path.exists())
        vector_version = conn.execute("SELECT vector_version()").fetchone()[0]
        vector_backend = conn.execute("SELECT vector_backend()").fetchone()[0]
        return {
            "database_file": str(settings.db_path),
            "storage_bytes_including_wal_sidecars": storage_bytes,
            "documents": documents,
            "chunks": chunks,
            "embedding_models": models,
            "embedding_dimension": settings.dimension,
            "sqlite_vector_version": vector_version,
            "vector_backend": vector_backend,
            "search_mode": "approximate" if settings.approximate_search else "exact",
            "result_budget_tokens": settings.max_result_tokens,
        }
    finally:
        conn.close()
