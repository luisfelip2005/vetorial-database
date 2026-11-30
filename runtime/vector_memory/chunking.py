from __future__ import annotations

import re

from .embeddings import get_model
from .settings import load_settings

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")

CHUNKING_VERSION = "structural-v6-lines"


def chunking_version(settings) -> str:
    return (
        f"{CHUNKING_VERSION}-tokens-{settings.chunk_tokens}"
        f"-overlap-{settings.overlap_tokens}"
    )


def _token_ids(text: str) -> list[int]:
    return get_model().tokenizer.encode(text, add_special_tokens=False, verbose=False)


def _window(text: str, limit: int, overlap: int) -> list[tuple[str, int]]:
    """Janela de tokens com sobreposição, usada só quando a seção excede o limite."""
    tokenizer = get_model().tokenizer
    ids = _token_ids(text)
    if not ids:
        return []
    pieces: list[tuple[str, int]] = []
    start = 0
    while start < len(ids):
        end = min(start + limit, len(ids))
        content = tokenizer.decode(ids[start:end], skip_special_tokens=True).strip()
        if content:
            pieces.append((content, end - start))
        if end >= len(ids):
            break
        start = end - overlap
    return pieces


def _headings(text: str) -> list[tuple[int, str]]:
    """Posições de heading fora de blocos de código cercados.

    Comentários como `# backup` dentro de ```bash não são títulos. Sem este filtro,
    o chunking quebra o documento no meio de um exemplo de shell.
    """
    found: list[tuple[int, str]] = []
    offset = 0
    fence: tuple[str, int] | None = None
    for line in text.splitlines(keepends=True):
        fence_match = FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if fence is None:
                fence = (marker[0], len(marker))
            elif marker[0] == fence[0] and len(marker) >= fence[1]:
                fence = None
        elif fence is None:
            match = HEADING_RE.match(line)
            if match:
                found.append((offset + match.start(), match.group(2).strip()))
        offset += len(line)
    return found


def _line_at(text: str, offset: int) -> int:
    """Linha 1-based de um deslocamento de caractere."""
    return text.count("\n", 0, max(0, offset)) + 1


def _sections(text: str) -> list[tuple[str, str, int, int]]:
    """Divide em (heading, corpo, linha inicial, linha final), mantendo o heading."""
    matches = _headings(text)
    if not matches:
        return [("", text.strip(), 1, _line_at(text, max(0, len(text) - 1)))]

    sections: list[tuple[str, str, int, int]] = []
    if matches[0][0] > 0:
        lead = text[: matches[0][0]].strip()
        if lead:
            sections.append(("", lead, 1, _line_at(text, max(0, matches[0][0] - 1))))
    for index, (start, heading) in enumerate(matches):
        end = matches[index + 1][0] if index + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            sections.append(
                (
                    heading[:120],
                    body,
                    _line_at(text, start),
                    _line_at(text, max(start, end - 1)),
                )
            )
    return sections


def split_into_chunks(text: str) -> list[tuple[str, int, str, int, int]]:
    """Divide por seção e agrupa seções curtas até o limite de tokens.

    Retorna (texto, tokens, heading, start_line, end_line). Seções maiores que o
    limite caem na janela com sobreposição; a janela herda o intervalo da seção.
    Cortar por estrutura evita chunk começando no meio de tabela.
    """
    settings = load_settings()
    limit = settings.chunk_tokens
    overlap = settings.overlap_tokens
    chunks: list[tuple[str, int, str, int, int]] = []
    buffer: list[tuple[str, str, int, int]] = []
    buffer_tokens = 0

    def flush() -> None:
        nonlocal buffer, buffer_tokens
        if not buffer:
            return
        heading = buffer[0][0]
        body = "\n\n".join(part for _, part, _, _ in buffer)
        chunks.append((body, buffer_tokens, heading, buffer[0][2], buffer[-1][3]))
        buffer = []
        buffer_tokens = 0

    for heading, body, start_line, end_line in _sections(text):
        tokens = len(_token_ids(body))
        if tokens == 0:
            continue
        if tokens > limit:
            flush()
            for piece, count in _window(body, limit, overlap):
                chunks.append((piece, count, heading, start_line, end_line))
            continue
        if buffer_tokens + tokens > limit:
            flush()
        buffer.append((heading, body, start_line, end_line))
        buffer_tokens += tokens

    flush()
    return chunks
