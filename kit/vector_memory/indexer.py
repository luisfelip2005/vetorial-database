from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from .chunking import chunking_version, split_into_chunks
from .db import connect
from .embeddings import embed_passages
from .settings import load_settings

SUPPORTED_SUFFIXES = {".md", ".mdx", ".txt", ".rst"}
MAX_FILE_BYTES = 2 * 1024 * 1024
EXCLUDED_DIRS = {".git", ".venv", "venv", "node_modules", "dist", "build", ".local"}


def _safe_knowledge_path(raw_path: str | Path) -> Path:
    settings = load_settings()
    root = settings.knowledge_root.resolve()
    candidate = Path(raw_path).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    candidate = candidate.resolve()

    if candidate != root and root not in candidate.parents:
        raise ValueError("Por segurança, só é permitido indexar caminhos dentro de knowledge/.")
    return candidate


def _title_from_content(path: Path, content: str) -> str:
    for line in content.splitlines()[:30]:
        stripped = line.strip()
        if stripped.startswith("#"):
            title = stripped.lstrip("#").strip()
            if title:
                return title[:200]
    return path.stem.replace("_", " ").replace("-", " ")[:200]


def _candidate_files(target: Path, recursive: bool) -> list[Path]:
    if target.is_file():
        return [target]
    if not target.is_dir():
        raise FileNotFoundError(f"Caminho não encontrado: {target}")

    if recursive:
        files = []
        for path in target.rglob("*"):
            if any(part in EXCLUDED_DIRS for part in path.relative_to(target).parts[:-1]):
                continue
            if path.is_file() and not path.is_symlink():
                files.append(path)
        return sorted(files)
    return sorted(p for p in target.iterdir() if p.is_file() and not p.is_symlink())


def index_path(
    raw_path: str | Path,
    recursive: bool = True,
    prune: bool = False,
    dry_run: bool = False,
) -> dict:
    """Index curated docs. Pruning is opt-in and allowed only for full knowledge/ sync.

    `dry_run=True` reports what would change without writing, embedding or touching
    the database. It is safe to call from the MCP before an expensive reindex.
    """
    settings = load_settings()
    settings.knowledge_root.mkdir(parents=True, exist_ok=True)
    root = settings.knowledge_root.resolve()
    target = _safe_knowledge_path(raw_path)
    if not target.exists():
        raise FileNotFoundError(f"Caminho não encontrado: {target}")
    if prune and (target != root or not recursive):
        raise ValueError("--prune só é permitido ao sincronizar a pasta knowledge/ inteira recursivamente.")

    files = _candidate_files(target, recursive)
    current_chunking_version = chunking_version(settings)
    conn = connect()
    indexed = skipped = ignored = pruned = would_index = 0
    seen_paths: set[str] = set()
    changed_any = False
    try:
        for path in files:
            resolved = path.resolve()
            if resolved != root and root not in resolved.parents:
                ignored += 1
                continue
            if path.suffix.lower() not in SUPPORTED_SUFFIXES or path.stat().st_size > MAX_FILE_BYTES:
                ignored += 1
                continue

            raw = path.read_bytes()
            if b"\x00" in raw:
                ignored += 1
                continue
            try:
                content = raw.decode("utf-8").strip()
            except UnicodeDecodeError:
                ignored += 1
                continue
            if not content:
                ignored += 1
                continue

            rel_path = resolved.relative_to(root).as_posix()
            seen_paths.add(rel_path)
            content_hash = hashlib.sha256(raw).hexdigest()
            current = conn.execute(
                "SELECT content_sha256, embedding_model, chunking_version "
                "FROM memory_documents WHERE source_path = ?",
                (rel_path,),
            ).fetchone()
            if (
                current
                and current["content_sha256"] == content_hash
                and current["embedding_model"] == settings.model_name
                and current["chunking_version"] == current_chunking_version
            ):
                skipped += 1
                continue

            if dry_run:
                would_index += 1
                continue

            title = _title_from_content(path, content)
            pieces = split_into_chunks(content)
            if not pieces:
                ignored += 1
                continue
            chunk_titles = [
                f"{title} — {section}"[:200] if section and section != title else title
                for _, _, section, _, _ in pieces
            ]
            # O embedding inclui o título do chunk: o trecho sozinho perde o contexto do documento.
            vectors = embed_passages(
                [
                    f"{chunk_title}\n{chunk_text}"
                    for chunk_title, (chunk_text, _, _, _, _) in zip(
                        chunk_titles, pieces, strict=True
                    )
                ]
            )
            document_id = str(uuid.uuid4())

            with conn:
                conn.execute("DELETE FROM memory_documents WHERE source_path = ?", (rel_path,))
                conn.execute(
                    "INSERT INTO memory_documents "
                    "(id, source_path, title, content_sha256, embedding_model, chunking_version) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (document_id, rel_path, title, content_hash, settings.model_name, current_chunking_version),
                )
                conn.executemany(
                    "INSERT INTO memory_chunks "
                    "(document_id, chunk_index, title, source_path, content, token_count, "
                    "start_line, end_line, content_sha256, embedding, embedding_model) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, vector_as_f32(?, ?), ?)",
                    [
                        (
                            document_id,
                            index,
                            chunk_title,
                            rel_path,
                            chunk_text,
                            token_count,
                            start_line,
                            end_line,
                            hashlib.sha256(chunk_text.encode("utf-8")).hexdigest(),
                            vector,
                            settings.dimension,
                            settings.model_name,
                        )
                        for index, (
                            (chunk_text, token_count, _, start_line, end_line),
                            chunk_title,
                            vector,
                        ) in enumerate(zip(pieces, chunk_titles, vectors, strict=True))
                    ],
                )
            indexed += 1
            changed_any = True

        if prune:
            stored_paths = [
                row[0] for row in conn.execute("SELECT source_path FROM memory_documents").fetchall()
            ]
            stale_paths = [source for source in stored_paths if source not in seen_paths]
            if stale_paths:
                if dry_run:
                    pruned = len(stale_paths)
                else:
                    with conn:
                        conn.executemany(
                            "DELETE FROM memory_documents WHERE source_path = ?",
                            [(source,) for source in stale_paths],
                        )
                    pruned = len(stale_paths)
                    changed_any = True

        if changed_any:
            with conn:
                conn.execute(
                    "INSERT INTO memory_metadata(key, value) VALUES ('quantization_ready', 'false') "
                    "ON CONFLICT(key) DO UPDATE SET value = 'false'"
                )
    finally:
        conn.close()

    return {
        "indexed_documents": indexed,
        "would_index_documents": would_index,
        "unchanged_documents": skipped,
        "ignored_files": ignored,
        "pruned_documents": pruned,
        "dry_run": dry_run,
        "chunking_version": current_chunking_version,
    }
