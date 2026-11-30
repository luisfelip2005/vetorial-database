from __future__ import annotations

import hashlib
import os
import re
import uuid
from contextlib import contextmanager, nullcontext
from pathlib import Path
from typing import Iterator

from .chunking import chunking_version, split_into_chunks
from .db import connect
from .embeddings import embed_passages
from .settings import load_settings

SUPPORTED_SUFFIXES = {".md", ".mdx", ".txt", ".rst"}
MAX_FILE_BYTES = 2 * 1024 * 1024
EXCLUDED_DIRS = {".git", ".venv", "venv", "node_modules", "dist", "build", ".local"}
MAX_IGNORED_REPORTED = 100

# Nomes que nunca entram no índice, mesmo dentro de knowledge/.
_SENSITIVE_NAMES = (
    re.compile(r"^\.env(\..*)?$", re.IGNORECASE),
    re.compile(r".*\.(pem|key|p12|pfx|jks|keystore|kdbx|ovpn)$", re.IGNORECASE),
    re.compile(r"^id_(rsa|dsa|ecdsa|ed25519)(\.pub)?$", re.IGNORECASE),
    re.compile(r"^(credentials|secrets?)(\..*)?$", re.IGNORECASE),
)
# Padrões de alto sinal. Um falso positivo custa um documento ignorado; um falso
# negativo custa uma credencial dentro do banco e do contexto do modelo.
_SECRET_CONTENT = (
    re.compile(rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"),
    re.compile(rb"AKIA[0-9A-Z]{16}"),
    re.compile(rb"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(rb"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(rb"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(rb"AIza[0-9A-Za-z_-]{35}"),
    re.compile(rb"sk-ant-[A-Za-z0-9_-]{20,}"),
    re.compile(rb"sk-[A-Za-z0-9]{32,}"),
)


def _secret_scan_enabled() -> bool:
    return os.getenv("VECTOR_MEMORY_SECRET_SCAN", "1").strip().lower() not in {"0", "false", "no"}


def _is_sensitive_name(path: Path) -> bool:
    name = path.name
    return any(pattern.match(name) or pattern.fullmatch(name) for pattern in _SENSITIVE_NAMES)


def _looks_sensitive(raw: bytes) -> bool:
    return any(pattern.search(raw) for pattern in _SECRET_CONTENT)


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


def _embedding_key(title: str, text: str) -> tuple[str, str]:
    """Identidade do embedding: exatamente título e texto que o modelo recebe."""
    return (title, hashlib.sha256(text.encode("utf-8")).hexdigest())


def _missing_embedding_keys(
    keys: list[tuple[str, str]], reusable: dict[tuple[str, str], bytes]
) -> list[tuple[str, str]]:
    """Chaves que precisam de embedding novo, sem repetir a mesma chave."""
    missing: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for key in keys:
        if key in reusable or key in seen:
            continue
        seen.add(key)
        missing.append(key)
    return missing


@contextmanager
def _index_lock(settings) -> Iterator[None]:
    """Serializa indexações (timer + manual) para não disputar o banco."""
    lock_path = settings.db_path.parent / "index.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        import fcntl
    except ImportError:
        fcntl = None  # Windows
    try:
        import msvcrt
    except ImportError:
        msvcrt = None  # POSIX

    with lock_path.open("a+b") as handle:
        if fcntl is not None:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RuntimeError(
                    "Outra indexação está em andamento; aguarde e tente de novo."
                ) from exc
            try:
                yield
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)
            return

        if msvcrt is not None:
            # msvcrt trava um byte a partir da posição atual; o arquivo pode nascer vazio.
            if handle.seek(0, 2) == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError(
                    "Outra indexação está em andamento; aguarde e tente de novo."
                ) from exc
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            return

        yield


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
    if prune and not files:
        # Pasta vazia, sync parado ou ponto de montagem ausente: apagar o índice
        # inteiro nesse estado não tem volta e esconde o problema real.
        raise ValueError("--prune abortado: nenhum documento encontrado em knowledge/.")

    current_chunking_version = chunking_version(settings)
    lock = _index_lock(settings) if not dry_run else nullcontext()
    indexed = skipped = ignored = pruned = would_index = 0
    embedded_chunks = reused_chunks = 0
    ignored_details: list[dict[str, str]] = []
    seen_paths: set[str] = set()
    changed_any = False
    with lock:
        conn = connect()
        try:
            def ignore(path: Path, reason: str) -> None:
                nonlocal ignored
                ignored += 1
                if len(ignored_details) < MAX_IGNORED_REPORTED:
                    ignored_details.append({"path": str(path), "reason": reason})

            for path in files:
                resolved = path.resolve()
                if resolved != root and root not in resolved.parents:
                    ignore(path, "fora de knowledge/")
                    continue
                if _is_sensitive_name(path):
                    ignore(path, "nome de arquivo sensível")
                    continue
                if path.suffix.lower() not in SUPPORTED_SUFFIXES:
                    ignore(path, f"extensão não suportada: {path.suffix or '(sem extensão)'}")
                    continue
                if path.stat().st_size > MAX_FILE_BYTES:
                    ignore(path, f"maior que {MAX_FILE_BYTES // (1024 * 1024)} MB")
                    continue

                raw = path.read_bytes()
                if _secret_scan_enabled() and _looks_sensitive(raw):
                    ignore(path, "possível segredo no conteúdo")
                    continue
                if b"\x00" in raw:
                    ignore(path, "binário")
                    continue
                try:
                    content = raw.decode("utf-8").strip()
                except UnicodeDecodeError:
                    ignore(path, "não é UTF-8")
                    continue
                if not content:
                    ignore(path, "vazio")
                    continue

                rel_path = resolved.relative_to(root).as_posix()
                seen_paths.add(rel_path)
                content_hash = hashlib.sha256(raw).hexdigest()
                current = conn.execute(
                    "SELECT id, content_sha256, embedding_model, chunking_version "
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
                    ignore(path, "sem trechos indexáveis")
                    continue
                chunk_titles = [
                    f"{title} — {section}"[:200] if section and section != title else title
                    for _, _, section, _, _ in pieces
                ]
                # O embedding inclui o título do chunk: o trecho sozinho perde o contexto do documento.
                chunk_entries = [
                    (_embedding_key(chunk_title, chunk_text), f"{chunk_title}\n{chunk_text}")
                    for chunk_title, (chunk_text, _, _, _, _) in zip(
                        chunk_titles, pieces, strict=True
                    )
                ]
                keys = [key for key, _ in chunk_entries]
                key_texts = dict(chunk_entries)

                # Reaproveita o vetor de trechos idênticos do estado anterior do documento.
                reusable: dict[tuple[str, str], bytes] = {}
                if current is not None:
                    reusable = {
                        (row["title"], row["content_sha256"]): row["embedding"]
                        for row in conn.execute(
                            "SELECT title, content_sha256, embedding FROM memory_chunks "
                            "WHERE document_id = ? AND embedding_model = ?",
                            (current["id"], settings.model_name),
                        ).fetchall()
                    }
                missing = _missing_embedding_keys(keys, reusable)
                computed: dict[tuple[str, str], bytes] = {}
                if missing:
                    computed = dict(
                        zip(missing, embed_passages([key_texts[key] for key in missing]), strict=True)
                    )
                vectors = [
                    reusable[key] if key in reusable else computed[key] for key in keys
                ]
                embedded_chunks += len(missing)
                reused_chunks += len(keys) - len(missing)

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
        "ignored": ignored_details,
        "pruned_documents": pruned,
        "embedded_chunks": embedded_chunks,
        "reused_chunks": reused_chunks,
        "dry_run": dry_run,
        "chunking_version": current_chunking_version,
    }
