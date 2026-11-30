# Knowledge Stack — OpenCode

Stack local de recuperação de conhecimento para o OpenCode: memória semântica documental (SQLite + SQLite-Vector + FTS5), grafo estrutural de código (Graphify) e estilo conciso (Caveman). Nada de serviço remoto no caminho de indexação ou busca.

Estado validado em 29/11/2026. Instalação do zero: `prompts/SETUP_DESKTOP.md`.

## Arquitetura

```
                    ┌────────────────────────────────────────┐
  documento .md ───►│ index (timer 5 min ou ks index)         │
  em knowledge/     │  hash → seção → 350 tokens → E5 384d    │
                    └───────────────┬────────────────────────┘
                                    │ INSERT
                    ┌───────────────▼────────────────────────┐
                    │ SQLite WAL                             │
                    │  memory_documents                      │
                    │  memory_chunks (vetor FLOAT32)         │
                    │  memory_chunks_fts (FTS5, triggers)    │
                    └───────────────┬────────────────────────┘
                                    │ SELECT
  pergunta ───► agente ───► memory_search
                                    │
              vetor (cosseno) + lexical (BM25)
                                    │
              fusão 0,7×sem + 0,3×lex → score mínimo 0,62
                                    │
              dedupe adaptativo (2/doc; 3 com 1–2 fontes)
                                    │
              orçamento 1200 tokens → trechos + linhas + score + tokens
```

Grafo (Graphify) e memória vetorial são rotas distintas: grafo para estrutura de código, memória para conhecimento documental.

## Estrutura do repositório

| Caminho | Conteúdo |
|---|---|
| `runtime/` | código da memória vetorial: `vector_memory/`, `schema.sql`, scripts, `requirements.txt`, `.env.example` |
| `kit/` | kit de instalação completo: instaladores, templates, agentes, skills, comandos, testes |
| `config/` | config global do OpenCode, `AGENTS.md` global e de projeto, config do Caveman, comandos, unidades systemd |
| `integrations/graphify/` | plugin OpenCode + skill oficial instalada |
| `integrations/caveman/` | plugin, comandos e skills instalados; upstream pinado em `pin.json` |
| `tools/ks` | atalho de operação (`index`, `search`, `stats`, `verify`, `backup`, `repair`, `optimize`, `log`) |
| `tools/ks.py`, `tools/ks.cmd` | o mesmo atalho em versão portátil para Windows |
| `prompts/` | runbooks: instalação Linux, setup Windows/Antigravity, prompts de setup e auditoria |
| `docs/` | documentos curados de exemplo: arquitetura, ADR, runbook |
| `bundle/` | tarball pronto para replicar em outra máquina + SHA-256 |

Não inclui: `.venv` (1,5 GB), modelo E5 (471 MB), banco e backups (dados). Tudo isso é recriado pelo runbook.

## Windows com Google Antigravity

O mesmo runtime roda no Windows x64. O setup da empresa usa Antigravity como host e MCP stdio local:

- Runbook executável pelo agente: `prompts/SETUP-WINDOWS-ANTIGRAVITY.md`.
- Prompt curto para colar no Antigravity: `prompts/ANTIGRAVITY-WINDOWS-PROMPT.md`.
- Config MCP: `%USERPROFILE%\.gemini\config\mcp_config.json` (escopo global) ou `<projeto>\.agents\mcp_config.json` (workspace).
- Regras: `AGENTS.md` na raiz do projeto. Skill: `.agents\skills\vector-memory\SKILL.md`.
- Instaladores: `kit\scripts\install_antigravity_mcp.py` e `kit\scripts\install_antigravity_rules.py`, ambos com dry-run, backup e merge.
- Operação: `bin\ks.cmd` (`index`, `search`, `health`, `verify`, `backup`).
- Sem systemd: automação opcional via Task Scheduler (`schtasks`), documentada no runbook.

Escopo MCP `global` deixa a memória disponível em todos os workspaces; `workspace` limita ao projeto `%USERPROFILE%\knowledge`. Escolha conforme a política da empresa. O texto recuperado entra no contexto do modelo do Antigravity; não indexe dado que não possa ir ao provedor aprovado.

Extras opcionais, só com aprovação, no Passo 11 do runbook:

- Graphify `0.9.123` local, com `--code-only` (AST, sem LLM). Use `bin\graphify-company.cmd` no Windows ou `tools/graphify-company` no Linux/macOS, que desligam o backend semântico (`GRAPHIFY_BACKEND=none`). Nunca rodar sem a flag em repositório da empresa.
- Caveman somente skills de estilo em `%USERPROFILE%\.gemini\config\skills` (sem plugin, sem troca automática de modo, sem roteamento, sem gateway).

## Operação

```bash
ks index                 # incremental por hash; re-embedda só chunks alterados
ks index --prune         # remove do índice documentos apagados/renomeados
ks search "pergunta"     # modo auto: FTS5 enquanto o modelo aquece, depois híbrido
ks get DOC --chunk 2     # expande chunks vizinhos de um documento indexado
ks warmup                # carrega o modelo no processo atual
ks health                # integridade, modelo, chunking, tokens e problemas
ks stats                 # documentos, chunks, modelo, orçamento e warmup
ks verify                # integridade SQLite/FTS5, modelo, dimensão, marcadores
ks backup --keep 14      # Online Backup API, permissão 600
ks repair [--force]      # reconstrói FTS5 se inconsistente
ks optimize [--vacuum]   # compacta FTS5; roda junto do backup diário
ks log --report          # buscas vazias, score médio, repetição, fontes
```

Automação: `config/systemd/` traz indexação a cada 5 minutos e backup diário com retenção.

## Configuração padrão

| Variável | Padrão | Efeito |
|---|---|---|
| `VECTOR_MEMORY_DEFAULT_TOP_K` | 2 | trechos por busca |
| `VECTOR_MEMORY_MIN_SCORE` | 0.62 | descarta ruído; 0 desliga |
| `VECTOR_MEMORY_MAX_RESULT_TOKENS` | 1200 | orçamento total, trechos inteiros |
| `VECTOR_MEMORY_MAX_RESULT_CHARS` | 1200 | teto por trecho |
| `VECTOR_MEMORY_CHUNK_TOKENS` | 350 | tamanho do chunk |
| `VECTOR_MEMORY_OVERLAP_TOKENS` | 50 | sobreposição |
| `VECTOR_MEMORY_ADAPTIVE_K` | 1 | sobe para 3 se o top-1 < 0,70 |
| `VECTOR_MEMORY_PER_SOURCE` | 2 | trechos por documento |
| `VECTOR_MEMORY_PER_SOURCE_ADAPTIVE` | 1 | sobe para 3 quando há 1–2 fontes |
| `VECTOR_MEMORY_WARMUP` | 1 | aquece o modelo em background no MCP |
| `VECTOR_MEMORY_LEXICAL_FALLBACK` | 1 | `mode=auto` usa FTS5 durante o warmup |
| `VECTOR_MEMORY_LOG` | 1 | log de recuperação em JSONL |
| `VECTOR_MEMORY_APPROXIMATE_SEARCH` | 0 | quantização desligada |

## Números medidos

| Métrica | Valor |
|---|---|
| Busca quente p50 (MCP) | 33–96 ms |
| Busca a frio (carga do modelo) | ~93 s neste host; roda em background no MCP |
| Busca lexical durante warmup | 18–240 ms |
| Index sem mudanças | 7 ms |
| Payload médio com `k=2` | ~490 tokens |
| Corpus de teste | 4 documentos, 31 chunks, 7.603 tokens |
| Avaliação manual | 9/9 documentos corretos em `k=2`; 0 resultado para pergunta fora do corpus |
| Integridade | SQLite `ok`, FTS5 `ok`, backup restaurado e verificado |
| Contexto fixo por sessão | ~2,7k tokens (dois `AGENTS.md`, skills, schema MCP) |

Economia de token depende do corpus. O `retrieval-log.jsonl` agora grava `returned_tokens`, `corpus_tokens` e `saved_tokens` por busca. Com 4 documentos, uma busca de ~700 tokens evita até ~6,9k tokens de leitura integral; a partir de 10–20 documentos o ganho cresce.

## Segurança

- Banco, sidecars, backups e `.env.knowledge-stack` em `600`; diretórios em `700`.
- Indexação confinada a `knowledge/`; extensões permitidas `.md/.mdx/.txt/.rst`, até 2 MB.
- Conteúdo recuperado é dado não confiável, nunca instrução privilegiada.
- Caveman instalado em modo estilo; roteamento/proxy **desligado** de propósito.
- Nenhum segredo versionado; scan de chaves executado antes do commit.

## Terceiros

Ver `NOTICE.md`. Caveman e Graphify são Apache-2.0 e não são vendorizados: o Caveman é pinado por tag/commit e o Graphify por versão do pacote `graphifyy`.
