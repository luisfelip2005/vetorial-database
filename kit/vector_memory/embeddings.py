from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

from .settings import load_settings


@lru_cache(maxsize=1)
def get_model():
    # Import PyTorch/Sentence-Transformers only when embeddings are actually needed.
    from sentence_transformers import SentenceTransformer

    settings = load_settings()
    try:
        model = SentenceTransformer(settings.model_name, device="cpu")
    except Exception as exc:  # noqa: BLE001 - mensagem acionável vale mais que o tipo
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
        raise ValueError(
            f"O modelo {settings.model_name!r} gera vetores de dimensão {actual_dimension}, "
            f"mas VECTOR_MEMORY_DIMENSION está configurado como {settings.dimension}. "
            "Altere a configuração somente antes de criar/reindexar uma base nova."
        )
    return model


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
