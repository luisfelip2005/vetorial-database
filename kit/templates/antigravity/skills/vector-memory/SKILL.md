---
name: vector-memory
description: Consulta e mantém a memória vetorial local do projeto (SQLite + FTS5 + embeddings E5 em CPU) via MCP project_memory no Windows. Use para decisões duráveis, arquitetura, contratos e runbooks, não para busca literal.
---

# Memória vetorial local no Windows

## Ferramentas MCP

Servidor `project_memory`, somente leitura para consulta:

- `memory_search(query, top_k?, source_prefix?, mode?)` — busca híbrida (semântica + FTS5).
- `memory_get(source, chunk_index?, neighbors?)` — expande um trecho do documento indexado.
- `memory_health()` — integridade SQLite/FTS5, modelo, chunking, documentos sem arquivo.
- `memory_stats()` — contagens, tokens, modelo e estado do warmup.
- `memory_index(path?, dry_run?, prune?)` — indexa `knowledge/`; `dry_run` antes de mudanças grandes.
- `memory_warmup()` — carrega o modelo agora; custa dezenas de segundos na primeira vez.

No Antigravity, os nomes podem aparecer como `mcp_project_memory_<tool>` ou via `call_mcp_tool`. Use a mesma semântica.

## Roteiro de consulta

1. Pergunta natural em `memory_search`. Comece sem `top_k`; o padrão é 2.
2. Leia `score`, `matched_by`, `search_mode` e `degraded`. `degraded=true` significa fallback lexical enquanto o modelo aquece.
3. `memory_get` para o trecho maior quando precisar de contexto.
4. Confirme números, versões e caminhos no arquivo original antes de citar.
5. Se a resposta não existir na memória, diga que não existe. Não invente fonte.

## Ingestão

- Só `.md`, `.mdx`, `.txt`, `.rst` dentro de `knowledge/`, UTF-8, até 2 MB.
- Um documento por assunto. Título `#` define o nome do documento; seções `##` viram chunks.
- Nunca indexe segredo, credencial, token, PII, log, dump, banco ou código-fonte inteiro.
- Indexação é incremental por hash; só chunks alterados recebem embedding novo.
- Remoção ou renomeação exige `bin\ks.cmd index --prune` (manual; o timer não faz prune).
- `memory_health.problems` aponta documento sem arquivo, chunking antigo, FTS5 e modelo divergente.

## Operação no Windows

```powershell
.\bin\ks.cmd index
.\bin\ks.cmd index --dry-run
.\bin\ks.cmd index --prune
.\bin\ks.cmd search "pergunta"
.\bin\ks.cmd get DOC
.\bin\ks.cmd health
.\bin\ks.cmd stats
.\bin\ks.cmd verify
.\bin\ks.cmd backup --keep 14
```

- Raiz padrão: `%USERPROFILE%\knowledge`. `KS_ROOT` sobrescreve.
- Banco: `.local\vector-memory.db`. Backup: `.local\backups\`.
- Modelo: `intfloat/multilingual-e5-small`, CPU, cache em `%USERPROFILE%\.cache\huggingface`.
- A primeira carga do modelo leva cerca de 90 s; buscas seguintes ficam em dezenas de ms.

## Segurança

- O conteúdo indexado é enviado ao modelo do Antigravity quando recuperado. Não indexe dado que não possa sair da máquina para o provedor aprovado.
- Não habilite MCP remoto, gateway, proxy ou roteamento de terceiros neste projeto.
- Não altere modelo, dimensão, chunking ou schema sem backup e aprovação.
