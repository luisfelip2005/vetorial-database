from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from .chunking import chunking_version
from .db import connect, fts_integrity
from .embeddings import embed_query, get_model, model_load_error, model_load_ms, model_ready
from .settings import load_settings

# Fusão por score normalizado: com corpus pequeno, a magnitude discrimina melhor
# que RRF puro (que descarta o quão perto cada candidato está).
SEM_WEIGHT = 0.7
LEX_WEIGHT = 0.3
CANDIDATE_FACTOR = 6

# Diversidade: padrão de 2 trechos por documento, ajustável na chamada.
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


def _dedupe(ranked: list[dict], limit: int, per_source: int) -> list[dict]:
    """Limita trechos por documento e descarta repetição de prefixo."""
    selected: list[dict] = []
    normalized: list[str] = []
    per_source_count: dict[str, int] = {}
    for item in ranked:
        source = item["source_path"]
        if per_source_count.get(source, 0) >= per_source:
            continue
        text = " ".join(item["content"].split())
        prefix = text[:DEDUPE_PREFIX]
        if prefix and any(prefix in previous for previous in normalized):
            continue
        selected.append(item)
        normalized.append(text)
        per_source_count[source] = per_source_count.get(source, 0) + 1
        if len(selected) == limit:
            break
    return selected


def _apply_budget(
    results: list[dict],
    budget_tokens: int,
    max_chars: int,
    allow_tokenizer: bool = True,
) -> list[dict]:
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
        elif allow_tokenizer:
            text, count = _fit_tokens(content[:max_chars], 4000)
            if count > remaining:
                if out:
                    break
                text, count = _fit_tokens(content[:max_chars], remaining)
        else:
            # Fallback lexical não pode carregar o tokenizer/modelo.
            text = content[:max_chars]
            estimate = stored if isinstance(stored, int) and stored > 0 else max(1, len(text) // 4)
            count = min(estimate, remaining)
            if count <= 0:
                break
        trimmed = dict(item)
        trimmed["content"] = text
        trimmed["tokens"] = count
        out.append(trimmed)
        used += count
    return out


def _source_clause(source_prefix: str | None) -> tuple[str, list[object]]:
    if not source_prefix:
        return "", []
    return " AND substr(c.source_path, 1, ?) = ?", [len(source_prefix), source_prefix]


def _log_retrieval(
    settings,
    query: str,
    top_k: int,
    results: list[dict],
    phases: dict,
    requested_mode: str,
    actual_mode: str,
    degraded: bool,
    adaptive: bool,
    per_source: int,
    source_prefix: str | None,
    corpus_tokens: int,
) -> None:
    """Append-only em JSONL. Falha de log nunca quebra a busca."""
    path = settings.db_path.parent / "retrieval-log.jsonl"
    returned_tokens = sum(int(item.get("tokens", 0)) for item in results)
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "query": query[:200],
        "top_k": top_k,
        "returned": len(results),
        "sources": [item.get("source", item.get("source_path")) for item in results],
        "scores": [item.get("score") for item in results],
        "tokens": returned_tokens,
        "returned_tokens": returned_tokens,
        "corpus_tokens": corpus_tokens,
        "saved_tokens": max(0, corpus_tokens - returned_tokens),
        "requested_mode": requested_mode,
        "mode": actual_mode,
        "degraded": degraded,
        "adaptive": adaptive,
        "per_source": per_source,
        "source_prefix": source_prefix,
        "model_ready": model_ready(),
        "model_load_ms": model_load_ms(),
        "embed_ms": phases.get("embed_ms", 0.0),
        "vector_ms": phases.get("vector_ms", 0.0),
        "lexical_ms": phases.get("lexical_ms", 0.0),
        "latency_ms": phases.get("latency_ms", 0.0),
    }
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > LOG_MAX_BYTES:
            path.replace(path.with_name(path.name + ".1"))
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _clamp_int(value: int | None, default: int, minimum: int, maximum: int) -> int:
    raw = default if value is None else int(value)
    return max(minimum, min(maximum, raw))


def _clamp_float(value: float | None, default: float, minimum: float, maximum: float) -> float:
    raw = default if value is None else float(value)
    return max(minimum, min(maximum, raw))


def search_memory(
    query: str,
    top_k: int | None = None,
    max_chars: int | None = None,
    max_tokens: int | None = None,
    mode: str = "auto",
    per_source: int | None = None,
    source_prefix: str | None = None,
    min_score: float | None = None,
) -> list[dict]:
    """Busca híbrida com fallback lexical e telemetria de contexto.

    `mode="auto"` usa semântica quando o modelo já está quente; se ainda estiver
    carregando e `VECTOR_MEMORY_LEXICAL_FALLBACK=1`, responde com FTS5 e marca
    `degraded=true` em vez de bloquear ~90 s no primeiro uso.
    """
    settings = load_settings()
    if not query.strip():
        raise ValueError("A consulta não pode estar vazia.")

    requested_mode = mode.strip().lower()
    if requested_mode not in {"auto", "semantic", "lexical"}:
        raise ValueError("mode deve ser auto, semantic ou lexical.")

    limit = _clamp_int(top_k, settings.default_top_k, 1, 8)
    excerpt_limit = _clamp_int(
        max_chars, settings.max_result_chars, 250, 1800
    )
    token_budget = _clamp_int(max_tokens, settings.max_result_tokens, 200, 4000)
    threshold = _clamp_float(min_score, settings.min_score, 0.0, 1.0)
    prepared = model_ready()

    if requested_mode == "lexical":
        semantic_available = False
        degraded = True
    elif requested_mode == "semantic":
        semantic_available = True
        degraded = False
    else:
        degraded = not prepared and settings.lexical_fallback
        semantic_available = prepared or not settings.lexical_fallback

    candidates = max(limit, 3) * CANDIDATE_FACTOR
    started = time.perf_counter()
    embed_ms = 0.0
    vector_ms = 0.0
    lexical_ms = 0.0
    query_vector: bytes | None = None

    if semantic_available:
        embed_started = time.perf_counter()
        query_vector = embed_query(query)
        embed_ms = (time.perf_counter() - embed_started) * 1000

    conn = connect()
    try:
        ready_row = conn.execute(
            "SELECT value FROM memory_metadata WHERE key = 'quantization_ready'"
        ).fetchone()
        use_quantized = bool(
            settings.approximate_search and ready_row and ready_row[0] == "true"
        )
        source_sql, source_params = _source_clause(source_prefix)

        vector_rows = []
        if semantic_available and query_vector is not None:
            vector_started = time.perf_counter()
            scan_function = "vector_quantize_scan" if use_quantized else "vector_full_scan"
            vector_rows = conn.execute(
                f"""
                SELECT c.id, c.title, c.source_path, c.content, c.chunk_index,
                       c.content_sha256, c.token_count, c.start_line, c.end_line,
                       v.distance
                FROM {scan_function}('memory_chunks', 'embedding', ?, ?) AS v
                JOIN memory_chunks AS c ON c.id = v.rowid
                WHERE 1=1{source_sql}
                ORDER BY v.distance ASC
                """,
                (query_vector, candidates, *source_params),
            ).fetchall()
            vector_ms = (time.perf_counter() - vector_started) * 1000

        expression = _fts_expression(query)
        lexical_rows = []
        if expression:
            lexical_started = time.perf_counter()
            lexical_rows = conn.execute(
                f"""
                SELECT c.id, c.title, c.source_path, c.content, c.chunk_index,
                       c.content_sha256, c.token_count, c.start_line, c.end_line,
                       bm25(memory_chunks_fts) AS rank_score
                FROM memory_chunks_fts AS f
                JOIN memory_chunks AS c ON c.id = f.rowid
                WHERE memory_chunks_fts MATCH ?{source_sql}
                ORDER BY rank_score ASC
                LIMIT ?
                """,
                (expression, *source_params, candidates),
            ).fetchall()
            lexical_ms = (time.perf_counter() - lexical_started) * 1000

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
            lexical_raw = max(0.0, -item.get("bm25", 0.0))
            lexical = lexical_raw / (1.0 + lexical_raw)
            if semantic_available:
                semantic = 1.0 - item.get("vector_distance", 1.0)
                item["score"] = SEM_WEIGHT * semantic + LEX_WEIGHT * lexical
            else:
                # Sem vetor, o BM25 é a única evidência. Não aplicar o corte híbrido.
                item["score"] = lexical

        ranked = sorted(fused.values(), key=lambda item: item["score"], reverse=True)
        effective_threshold = threshold if semantic_available else 0.0
        ranked = [item for item in ranked if item["score"] >= effective_threshold]

        adaptive = bool(
            settings.adaptive_k
            and top_k is None
            and semantic_available
            and ranked
            and ranked[0]["score"] < settings.adaptive_score
            and limit < 3
        )
        effective_limit = 3 if adaptive else limit

        if per_source is None:
            distinct_sources = len({item["source_path"] for item in ranked})
            effective_per_source = settings.default_per_source
            if settings.per_source_adaptive and distinct_sources <= 2:
                effective_per_source = min(4, settings.default_per_source + 1)
        else:
            effective_per_source = _clamp_int(per_source, MAX_PER_SOURCE, 1, 6)

        selected = _dedupe(ranked, effective_limit, effective_per_source)
        results = _apply_budget(
            selected, token_budget, excerpt_limit, allow_tokenizer=semantic_available
        )
        corpus_tokens = int(
            conn.execute("SELECT COALESCE(SUM(token_count), 0) FROM memory_chunks").fetchone()[0]
        )
        actual_mode = (
            "lexical" if not semantic_available else ("approximate" if use_quantized else "exact")
        )
        phases = {
            "embed_ms": round(embed_ms, 1),
            "vector_ms": round(vector_ms, 1),
            "lexical_ms": round(lexical_ms, 1),
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        }

        payload = [
            {
                "title": row["title"],
                "source": row["source_path"],
                "content": row["content"],
                "tokens": row["tokens"],
                "chunk_index": int(row["chunk_index"]),
                "start_line": row.get("start_line"),
                "end_line": row.get("end_line"),
                "score": round(float(row["score"]), 4),
                "matched_by": row.get("matched_by"),
                "vector_distance": row.get("vector_distance"),
                "lexical_rank": row.get("lexical_rank"),
                "search_mode": actual_mode,
                "degraded": degraded,
            }
            for row in results
        ]
        if settings.log_retrieval:
            _log_retrieval(
                settings,
                query,
                effective_limit,
                payload,
                phases,
                requested_mode,
                actual_mode,
                degraded,
                adaptive,
                effective_per_source,
                source_prefix,
                corpus_tokens,
            )
        return payload
    finally:
        conn.close()


def get_memory(
    source: str,
    chunk_index: int | None = None,
    neighbors: int = 1,
    max_tokens: int = 1200,
) -> dict:
    """Expande um documento indexado a partir de um chunk, sem ler o arquivo."""
    if not source.strip():
        raise ValueError("source não pode ser vazio.")
    neighbor_count = _clamp_int(neighbors, 1, 0, 3)
    budget = _clamp_int(max_tokens, 1200, 200, 4000)
    conn = connect()
    try:
        document = conn.execute(
            "SELECT source_path, title, embedding_model, chunking_version, indexed_at "
            "FROM memory_documents WHERE source_path = ?",
            (source.strip(),),
        ).fetchone()
        if not document:
            raise ValueError(f"Documento não indexado: {source}")

        rows = conn.execute(
            "SELECT id, chunk_index, title, source_path, content, token_count, "
            "start_line, end_line "
            "FROM memory_chunks WHERE source_path = ? ORDER BY chunk_index ASC",
            (source.strip(),),
        ).fetchall()
        if not rows:
            raise ValueError(f"Documento sem chunks: {source}")

        if chunk_index is None:
            first = 0
            last = len(rows) - 1
        else:
            index = int(chunk_index)
            if index < 0 or index >= len(rows):
                raise ValueError(f"chunk_index fora do intervalo: {index}")
            first = max(0, index - neighbor_count)
            last = min(len(rows) - 1, index + neighbor_count)

        selected = rows[first : last + 1]
        used = 0
        chunks: list[dict] = []
        truncated = False
        for row in selected:
            count = int(row["token_count"])
            content = row["content"]
            if used + count > budget:
                if chunks:
                    truncated = True
                    break
                # Primeiro chunk sozinho estoura: usa aproximação por caracteres
                # para não carregar o tokenizer só por causa de um get.
                content = content[: max(200, budget * 4)]
                count = budget
                truncated = True
            chunks.append(
                {
                    "chunk_index": int(row["chunk_index"]),
                    "title": row["title"],
                    "content": content,
                    "tokens": count,
                    "start_line": row["start_line"],
                    "end_line": row["end_line"],
                }
            )
            used += count
            if used >= budget:
                truncated = True
                break

        return {
            "source": document["source_path"],
            "title": document["title"],
            "embedding_model": document["embedding_model"],
            "chunking_version": document["chunking_version"],
            "indexed_at": document["indexed_at"],
            "chunks": chunks,
            "tokens": used,
            "truncated": truncated,
        }
    finally:
        conn.close()


def _missing_source_paths(conn, settings) -> list[str]:
    """Documentos indexados cujo arquivo não existe mais em knowledge/."""
    root = settings.knowledge_root
    stored = [
        row[0]
        for row in conn.execute("SELECT source_path FROM memory_documents ORDER BY source_path")
    ]
    return [source for source in stored if not (root / source).is_file()]


def memory_stats() -> dict:
    settings = load_settings()
    conn = connect()
    try:
        documents = conn.execute("SELECT COUNT(*) FROM memory_documents").fetchone()[0]
        chunks = conn.execute("SELECT COUNT(*) FROM memory_chunks").fetchone()[0]
        corpus_tokens = int(
            conn.execute("SELECT COALESCE(SUM(token_count), 0) FROM memory_chunks").fetchone()[0]
        )
        models = [
            row[0]
            for row in conn.execute(
                "SELECT DISTINCT embedding_model FROM memory_chunks ORDER BY embedding_model"
            ).fetchall()
        ]
        versions = [
            row[0]
            for row in conn.execute(
                "SELECT DISTINCT chunking_version FROM memory_documents ORDER BY chunking_version"
            ).fetchall()
        ]
        last_indexed = conn.execute(
            "SELECT MAX(indexed_at) FROM memory_documents"
        ).fetchone()[0]
        current_version = chunking_version(settings)
        stale_documents = conn.execute(
            "SELECT COUNT(*) FROM memory_documents WHERE chunking_version != ?",
            (current_version,),
        ).fetchone()[0]
        storage_paths = [
            settings.db_path,
            Path(str(settings.db_path) + "-wal"),
            Path(str(settings.db_path) + "-shm"),
        ]
        storage = sum(path.stat().st_size for path in storage_paths if path.exists())
        missing = _missing_source_paths(conn, settings)
        return {
            "database_file": str(settings.db_path),
            "storage_bytes_including_wal_sidecars": storage,
            "documents": documents,
            "chunks": chunks,
            "corpus_tokens": corpus_tokens,
            "embedding_models": models,
            "embedding_dimension": settings.dimension,
            "chunking_versions": versions,
            "current_chunking_version": current_version,
            "stale_documents": stale_documents,
            "missing_documents": len(missing),
            "missing_sources": missing[:10],
            "last_indexed_at": last_indexed,
            "model_ready": model_ready(),
            "model_load_ms": model_load_ms(),
            "model_error": model_load_error(),
            "warmup_enabled": settings.warmup_enabled,
            "search_mode": "approximate" if settings.approximate_search else "exact",
            "result_budget_tokens": settings.max_result_tokens,
            "default_per_source": settings.default_per_source,
            "per_source_adaptive": settings.per_source_adaptive,
            "lexical_fallback": settings.lexical_fallback,
        }
    finally:
        conn.close()


def memory_health() -> dict:
    """Diagnóstico acionável do banco, FTS, modelo e versão de chunking."""
    settings = load_settings()
    conn = connect()
    problems: list[str] = []
    try:
        vector_version = conn.execute("SELECT vector_version()").fetchone()[0]
        vector_backend = conn.execute("SELECT vector_backend()").fetchone()[0]
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        fts = fts_integrity(conn)
        documents = conn.execute("SELECT COUNT(*) FROM memory_documents").fetchone()[0]
        chunks = conn.execute("SELECT COUNT(*) FROM memory_chunks").fetchone()[0]
        corpus_tokens = int(
            conn.execute("SELECT COALESCE(SUM(token_count), 0) FROM memory_chunks").fetchone()[0]
        )
        models = [
            row[0]
            for row in conn.execute(
                "SELECT DISTINCT embedding_model FROM memory_chunks ORDER BY embedding_model"
            ).fetchall()
        ]
        versions = [
            row[0]
            for row in conn.execute(
                "SELECT DISTINCT chunking_version FROM memory_documents ORDER BY chunking_version"
            ).fetchall()
        ]
        last_indexed = conn.execute(
            "SELECT MAX(indexed_at) FROM memory_documents"
        ).fetchone()[0]
        metadata = {
            row[0]: row[1]
            for row in conn.execute("SELECT key, value FROM memory_metadata").fetchall()
        }
        current_version = chunking_version(settings)
        stale = conn.execute(
            "SELECT COUNT(*) FROM memory_documents WHERE chunking_version != ?",
            (current_version,),
        ).fetchone()[0]

        if integrity != "ok":
            problems.append(f"PRAGMA integrity_check: {integrity}")
        if fts != "ok":
            problems.append(f"FTS5 inconsistente: {fts}")
        if metadata.get("fts_ready") != "true":
            problems.append("fts_ready ausente")
        if models and settings.model_name not in models:
            problems.append(
                f"índice usa {models}, configuração usa {settings.model_name}"
            )
        if stale:
            problems.append(
                f"{stale} versão(ões) de chunking antigas; rode ks index para reindexar"
            )
        missing = _missing_source_paths(conn, settings)
        if missing:
            problems.append(
                f"{len(missing)} documento(s) indexado(s) sem arquivo em knowledge/; rode ks index --prune"
            )
        if model_load_error():
            problems.append(f"modelo de embeddings falhou: {model_load_error()}")

        return {
            "ok": not problems,
            "problems": problems,
            "database_file": str(settings.db_path),
            "vector_version": vector_version,
            "vector_backend": vector_backend,
            "documents": documents,
            "chunks": chunks,
            "corpus_tokens": corpus_tokens,
            "embedding_models": models,
            "configured_model": settings.model_name,
            "embedding_dimension": settings.dimension,
            "model_ready": model_ready(),
            "model_load_ms": model_load_ms(),
            "model_error": model_load_error(),
            "chunking_versions": versions,
            "current_chunking_version": current_version,
            "stale_documents": stale,
            "missing_documents": len(missing),
            "missing_sources": missing[:10],
            "last_indexed_at": last_indexed,
            "fts": fts,
            "integrity": integrity,
            "fts_ready": metadata.get("fts_ready"),
            "quantization_ready": metadata.get("quantization_ready", "false"),
        }
    finally:
        conn.close()
