from __future__ import annotations

import atexit
import os
import sys
import threading
import time
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .embeddings import warmup_model
from .indexer import index_path
from .search import (
    get_memory,
    memory_health as get_memory_health,
    memory_stats as get_memory_stats,
    search_memory,
)
from .settings import load_settings

mcp = FastMCP("project-memory")


@mcp.tool()
def memory_search(
    query: str,
    top_k: int | None = None,
    source_prefix: str | None = None,
    per_source: int | None = None,
    max_tokens: int | None = None,
    max_chars: int | None = None,
    min_score: float | None = None,
    mode: str = "auto",
) -> list[dict]:
    """Busca documental por significado + palavras-chave; retorna poucos trechos e suas fontes.

    mode=auto usa semântica quando o modelo já está quente; se ainda não estiver,
    cai para FTS5 e marca degraded=true. mode=semantic espera o modelo; lexical
    não usa embeddings. source_prefix restringe a uma pasta; per_source limita
    trechos por documento; max_tokens controla o orçamento devolvido.
    """
    return search_memory(
        query=query,
        top_k=top_k,
        max_chars=max_chars,
        max_tokens=max_tokens,
        mode=mode,
        per_source=per_source,
        source_prefix=source_prefix,
        min_score=min_score,
    )


@mcp.tool()
def memory_get(
    source: str,
    chunk_index: int | None = None,
    neighbors: int = 1,
    max_tokens: int = 1200,
) -> dict:
    """Expande um documento indexado a partir de um chunk; não lê o arquivo cru."""
    return get_memory(
        source=source,
        chunk_index=chunk_index,
        neighbors=neighbors,
        max_tokens=max_tokens,
    )


@mcp.tool()
def memory_index(
    path: str = ".",
    recursive: bool = True,
    prune: bool = False,
    dry_run: bool = False,
) -> dict:
    """Indexa documentos curados dentro de knowledge/.

    dry_run=true mostra o que mudaria sem carregar embeddings nem escrever.
    prune=true remove documentos ausentes; só é aceito ao sincronizar knowledge/ inteira.
    Só chunks alterados são re-embeddados; trechos idênticos reaproveitam o vetor.
    """
    return index_path(path, recursive=recursive, prune=prune, dry_run=dry_run)


@mcp.tool()
def memory_health() -> dict:
    """Diagnóstico de integridade SQLite/FTS5, modelo, chunking e índice."""
    return get_memory_health()


@mcp.tool()
def memory_warmup() -> dict:
    """Carrega o modelo de embeddings agora e devolve o custo de carregamento."""
    return warmup_model()


@mcp.tool()
def memory_stats() -> dict:
    """Contagens, modelo, chunking, tokens do corpus e estado do warmup."""
    return get_memory_stats()


def _log(message: str) -> None:
    """stdout pertence ao protocolo MCP; todo diagnóstico sai no stderr."""
    print(f"[project-memory] {message}", file=sys.stderr, flush=True)


def _install_exit_diagnostics(started: float) -> None:
    """Registra a saída do processo: o host MCP mostra apenas o stderr truncado no erro."""

    def report() -> None:
        uptime = time.perf_counter() - started
        _log(f"encerrando pid={os.getpid()} uptime={uptime:.0f}s")

    atexit.register(report)


def _preload_in_background() -> None:
    """Aquece o modelo sem bloquear o handshake stdio do MCP."""
    try:
        result = warmup_model()
        if result.get("ready"):
            _log(f"modelo quente em {result.get('load_ms')} ms")
        else:
            _log(f"warmup falhou: {result.get('error')}")
    except Exception as exc:  # noqa: BLE001 - não derrubar o servidor MCP
        _log(f"warmup falhou: {exc}")


if __name__ == "__main__":
    # MCP stdio: stdout pertence ao protocolo; logs vão para stderr.
    started = time.perf_counter()
    _log(f"iniciando pid={os.getpid()} cwd={Path.cwd()}")
    _install_exit_diagnostics(started)
    if load_settings().warmup_enabled:
        threading.Thread(
            target=_preload_in_background,
            name="memory-warmup",
            daemon=True,
        ).start()
    try:
        mcp.run(transport="stdio")
    except BaseException as exc:  # noqa: BLE001 - o motivo precisa chegar ao host MCP
        _log(f"servidor encerrou com erro: {type(exc).__name__}: {exc}")
        raise
