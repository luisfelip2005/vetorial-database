from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    project_root: Path
    db_path: Path
    knowledge_root: Path
    model_name: str
    dimension: int
    chunk_tokens: int
    overlap_tokens: int
    default_top_k: int
    max_result_chars: int
    max_result_tokens: int
    min_score: float
    adaptive_k: bool
    adaptive_score: float
    default_per_source: int
    per_source_adaptive: bool
    warmup_enabled: bool
    lexical_fallback: bool
    log_retrieval: bool
    approximate_search: bool


def load_settings() -> Settings:
    """Load project-local configuration without depending on caller's shell path."""
    root = Path.cwd().resolve()
    # Prefer the stack-specific file; then allow shared project .env as fallback.
    load_dotenv(root / ".env.knowledge-stack", override=False)
    load_dotenv(root / ".env", override=False)

    def resolve_path(raw: str) -> Path:
        path = Path(raw).expanduser()
        return (root / path).resolve() if not path.is_absolute() else path.resolve()

    chunk_tokens = int(os.getenv("VECTOR_MEMORY_CHUNK_TOKENS", "350"))
    overlap_tokens = int(os.getenv("VECTOR_MEMORY_OVERLAP_TOKENS", "50"))
    dimension = int(os.getenv("VECTOR_MEMORY_DIMENSION", "384"))
    top_k = int(os.getenv("VECTOR_MEMORY_DEFAULT_TOP_K", "2"))
    max_chars = int(os.getenv("VECTOR_MEMORY_MAX_RESULT_CHARS", "1200"))
    max_tokens = int(os.getenv("VECTOR_MEMORY_MAX_RESULT_TOKENS", "1200"))
    min_score = float(os.getenv("VECTOR_MEMORY_MIN_SCORE", "0.62"))
    adaptive_score = float(os.getenv("VECTOR_MEMORY_ADAPTIVE_SCORE", "0.70"))
    default_per_source = int(os.getenv("VECTOR_MEMORY_PER_SOURCE", "2"))
    per_source_adaptive = os.getenv("VECTOR_MEMORY_PER_SOURCE_ADAPTIVE", "1").lower() not in {
        "0", "false", "no"
    }
    warmup_enabled = os.getenv("VECTOR_MEMORY_WARMUP", "1").lower() not in {"0", "false", "no"}
    lexical_fallback = os.getenv("VECTOR_MEMORY_LEXICAL_FALLBACK", "1").lower() not in {
        "0", "false", "no"
    }

    if not 50 <= chunk_tokens <= 450:
        raise ValueError("VECTOR_MEMORY_CHUNK_TOKENS deve estar entre 50 e 450.")
    if not 0 <= overlap_tokens < chunk_tokens:
        raise ValueError("VECTOR_MEMORY_OVERLAP_TOKENS deve ser menor que o tamanho do chunk.")
    if dimension <= 0:
        raise ValueError("VECTOR_MEMORY_DIMENSION deve ser positivo.")
    if not 1 <= default_per_source <= 6:
        raise ValueError("VECTOR_MEMORY_PER_SOURCE deve estar entre 1 e 6.")

    return Settings(
        project_root=root,
        db_path=resolve_path(os.getenv("VECTOR_MEMORY_DB", ".local/vector-memory.db")),
        knowledge_root=resolve_path(os.getenv("VECTOR_MEMORY_ROOT", "knowledge")),
        model_name=os.getenv("VECTOR_MEMORY_MODEL", "intfloat/multilingual-e5-small"),
        dimension=dimension,
        chunk_tokens=chunk_tokens,
        overlap_tokens=overlap_tokens,
        default_top_k=max(1, min(8, top_k)),
        max_result_chars=max(300, min(2400, max_chars)),
        max_result_tokens=max(200, min(4000, max_tokens)),
        min_score=max(0.0, min(1.0, min_score)),
        adaptive_k=os.getenv("VECTOR_MEMORY_ADAPTIVE_K", "1").lower() not in {"0", "false", "no"},
        adaptive_score=max(0.0, min(1.0, adaptive_score)),
        default_per_source=default_per_source,
        per_source_adaptive=per_source_adaptive,
        warmup_enabled=warmup_enabled,
        lexical_fallback=lexical_fallback,
        log_retrieval=os.getenv("VECTOR_MEMORY_LOG", "1").lower() not in {"0", "false", "no"},
        approximate_search=os.getenv("VECTOR_MEMORY_APPROXIMATE_SEARCH", "0").lower() in {"1", "true", "yes"},
    )
