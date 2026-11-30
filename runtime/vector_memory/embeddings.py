from __future__ import annotations

import logging
import os
import threading
import time
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

from .settings import load_settings

# stderr curto importa: o host MCP devolve esse canal dentro da mensagem de erro e um
# pipe cheio pode bloquear o processo durante o warmup. Nada aqui muda o resultado.
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")

_QUIET_LOGGERS = (
    "httpx",
    "httpx2",
    "httpcore",
    "huggingface_hub",
    "sentence_transformers",
    "transformers",
    "urllib3",
    "filelock",
)


class _MinLevelFilter(logging.Filter):
    """Bloqueia INFO/DEBUG mesmo quando a biblioteca reajusta o nível depois."""

    def __init__(self, level: int = logging.WARNING) -> None:
        super().__init__()
        self.level = level

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno >= self.level


def _quiet_third_party_logs() -> None:
    """Rebaixa o log de terceiros para WARNING antes de carregar o modelo."""
    for name in _QUIET_LOGGERS:
        logger = logging.getLogger(name)
        logger.setLevel(logging.WARNING)
        if not any(isinstance(item, _MinLevelFilter) for item in logger.filters):
            logger.addFilter(_MinLevelFilter())


_MODEL: "SentenceTransformer | None" = None
_MODEL_LOCK = threading.Lock()
_MODEL_LOAD_MS = 0.0
_MODEL_LOAD_ERROR: str | None = None


def model_ready() -> bool:
    """True when the embedding model is already loaded in this process."""
    return _MODEL is not None


def model_load_ms() -> float:
    return round(_MODEL_LOAD_MS, 1)


def model_load_error() -> str | None:
    return _MODEL_LOAD_ERROR


def get_model():
    """Carrega o modelo uma vez, sob lock, sem importar PyTorch em buscas lexicais."""
    global _MODEL, _MODEL_LOAD_MS, _MODEL_LOAD_ERROR

    if _MODEL is not None:
        return _MODEL

    with _MODEL_LOCK:
        if _MODEL is not None:
            return _MODEL

        started = time.perf_counter()
        _MODEL_LOAD_ERROR = None
        # Import PyTorch/Sentence-Transformers only when embeddings are actually needed.
        _quiet_third_party_logs()
        from sentence_transformers import SentenceTransformer

        settings = load_settings()
        try:
            model = SentenceTransformer(settings.model_name, device="cpu")
        except Exception as exc:  # noqa: BLE001 - mensagem acionável vale mais que o tipo
            _MODEL_LOAD_ERROR = str(exc)
            raise RuntimeError(
                f"Não foi possível carregar o modelo {settings.model_name!r}. O primeiro uso baixa "
                "~471 MB para ~/.cache/huggingface e precisa de rede; depois funciona offline. "
                f"Erro original: {exc}"
            ) from exc

        # get_sentence_embedding_dimension foi renomeado; usa o nome novo quando existir.
        dimension_getter = getattr(model, "get_embedding_dimension", None) or (
            model.get_sentence_embedding_dimension
        )
        actual_dimension = dimension_getter()
        if actual_dimension != settings.dimension:
            _MODEL_LOAD_ERROR = (
                f"modelo gera {actual_dimension} dimensões; configuração usa {settings.dimension}"
            )
            raise ValueError(
                f"O modelo {settings.model_name!r} gera vetores de dimensão {actual_dimension}, "
                f"mas VECTOR_MEMORY_DIMENSION está configurado como {settings.dimension}. "
                "Altere a configuração somente antes de criar/reindexar uma base nova."
            )

        _MODEL = model
        _MODEL_LOAD_MS = (time.perf_counter() - started) * 1000
        return _MODEL


def warmup_model() -> dict:
    """Carrega o modelo e devolve um estado serializável para o MCP/CLI."""
    started = time.perf_counter()
    try:
        get_model()
        return {
            "ready": True,
            "load_ms": model_load_ms(),
            "wall_ms": round((time.perf_counter() - started) * 1000, 1),
            "error": None,
        }
    except Exception as exc:  # noqa: BLE001 - o estado de erro precisa chegar à UI
        return {
            "ready": False,
            "load_ms": model_load_ms(),
            "wall_ms": round((time.perf_counter() - started) * 1000, 1),
            "error": str(exc),
        }


def _encode(texts: list[str], prefix: str) -> np.ndarray:
    settings = load_settings()
    if not texts:
        return np.empty((0, settings.dimension), dtype=np.float32)

    model = get_model()
    vectors = model.encode(
        [f"{prefix}: {text}" for text in texts],
        normalize_embeddings=True,
        convert_to_numpy=True,
        batch_size=16,
        show_progress_bar=False,
    )
    vectors = np.asarray(vectors, dtype=np.float32)
    if vectors.ndim != 2 or vectors.shape[1] != settings.dimension:
        raise ValueError(f"Dimensão inesperada dos embeddings: {vectors.shape}.")
    return vectors


def embed_passages(texts: list[str]) -> list[bytes]:
    vectors = _encode(texts, "passage")
    return [row.tobytes() for row in vectors]


def embed_query(query: str) -> bytes:
    if not query.strip():
        raise ValueError("A consulta não pode estar vazia.")
    return _encode([query], "query")[0].tobytes()
