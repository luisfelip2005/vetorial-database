# Manifesto de versões

Gerado em 2026-11-30. Reproduz o estado exato da instalação validada.

## Ambiente

| Item | Versão |
|---|---|
| OS | Linux 7.2.15-4-omarchy x86_64 |
| Python | 3.14.8 |
| Node | 26.13.1 |
| npm | 11.20.0 |
| uv | 0.13.10 |
| OpenCode | 2.4.2 |
| Graphify (CLI `graphifyy`) | 0.9.123 |
| Caveman | v5.0.0, commit `4df9715` |
| SQLite | 3.54.0 |

## Dependências Python (`runtime/requirements.txt`)

| Pacote | Versão instalada |
|---|---|
| sqliteai-vector | 1.2.0 |
| sentence-transformers | 5.7.0 |
| transformers | 5.24.1 |
| torch | 2.15.0+cpu |
| mcp | 1.30.0 |
| numpy | 2.5.5 |

Modelo de embeddings: `intfloat/multilingual-e5-small`, 384 dimensões, CPU, cache em `~/.cache/huggingface` (471 MB).

## Integrações

| Componente | Origem | Pin |
|---|---|---|
| Graphify | `Graphify-Labs/graphify`, PyPI `graphifyy` | 0.9.123 |
| Caveman | `JuliusBrussee/caveman` | tag `v5.0.0`, commit `4df9715` |
| Plugin Graphify OpenCode | gerado por `graphify install --platform opencode` | arquivo em `integrations/graphify/` |
| Plugin Caveman OpenCode | `node installer/install.js --only opencode` | arquivos em `integrations/caveman/plugin/` |

## Artefatos

| Artefato | SHA-256 |
|---|---|
| `bundle/knowledge-stack-bundle-20261130.tar.gz` | `dfe3677050bd19325e5c9c04dfaaa92ab3ea7c3cf0c5be2bad2a2ace33f63f1d` |

## Plataformas

- Linux/macOS com OpenCode: instalação validada neste host (tabelas acima).
- Windows x64 com Google Antigravity: assets de setup incluídos (`prompts/SETUP-WINDOWS-ANTIGRAVITY.md`, `install_antigravity_mcp.py`, `install_antigravity_rules.py`, `tools/ks.py`, `tools/ks.cmd`). Scripts validados por testes unitários e dry-run em Linux; execução completa em Windows fica pendente de validação no host da empresa. Graphify (`--code-only`) e Caveman (skills apenas) são extras opcionais no Passo 11 do runbook.
- O lock de indexação usa `fcntl` em POSIX e `msvcrt` em Windows. `chmod` é best-effort onde o sistema não suporta POSIX.

## Configuração efetiva

- `VECTOR_MEMORY_DEFAULT_TOP_K=2`
- `VECTOR_MEMORY_MIN_SCORE=0.62`
- `VECTOR_MEMORY_MAX_RESULT_TOKENS=1200`
- `VECTOR_MEMORY_MAX_RESULT_CHARS=1200`
- `VECTOR_MEMORY_CHUNK_TOKENS=350`
- `VECTOR_MEMORY_OVERLAP_TOKENS=50`
- `VECTOR_MEMORY_ADAPTIVE_K=1`
- `VECTOR_MEMORY_ADAPTIVE_SCORE=0.70`
- `VECTOR_MEMORY_PER_SOURCE=2`
- `VECTOR_MEMORY_PER_SOURCE_ADAPTIVE=1`
- `VECTOR_MEMORY_WARMUP=1`
- `VECTOR_MEMORY_LEXICAL_FALLBACK=1`
- `VECTOR_MEMORY_LOG=1`
- `VECTOR_MEMORY_APPROXIMATE_SEARCH=0`
- `VECTOR_MEMORY_MODEL=intfloat/multilingual-e5-small`
- `VECTOR_MEMORY_DIMENSION=384`

## Schema do banco

`schema_version=1`, `fts_ready=true`, `quantization_ready=false`; `memory_chunks` inclui `start_line`/`end_line`.

Tabelas: `memory_documents`, `memory_chunks`, `memory_chunks_fts` (FTS5 external-content), `memory_metadata`, tabelas internas do SQLite-Vector e shadow tables do FTS5.

## Chunking

`structural-v6-lines-tokens-350-overlap-50`: divisão por seção markdown, agrupamento de seções curtas, janela com sobreposição e intervalos de linha por chunk.
