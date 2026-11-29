from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from .indexer import index_path
from .search import memory_stats as get_memory_stats, search_memory

mcp = FastMCP("project-memory")


@mcp.tool()
def memory_search(query: str, top_k: int | None = None) -> list[dict]:
    """Busca documental por significado + palavras-chave; retorna poucos trechos e suas fontes."""
    return search_memory(query=query, top_k=top_k)


@mcp.tool()
def memory_index(path: str = ".", recursive: bool = True) -> dict:
    """Indexa documentos curados Markdown/TXT/RST dentro de knowledge/. Não remove arquivos ausentes."""
    return index_path(path, recursive=recursive, prune=False)


@mcp.tool()
def memory_stats() -> dict:
    """Exibe contagens, modelo, versão SQLite-Vector e tamanho local do banco."""
    return get_memory_stats()


if __name__ == "__main__":
    # MCP stdio: stdout pertence ao protocolo; não imprimir mensagens fora dele.
    mcp.run(transport="stdio")
