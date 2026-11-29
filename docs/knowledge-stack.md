# Runbook — operar o Knowledge Stack

Comandos do dia a dia, usando o atalho `ks` (wrapper em `~/knowledge/bin/ks`, symlink em `~/.local/bin/ks`).

## Adicionar conhecimento

```bash
mkdir -p ~/knowledge/knowledge/runbooks
$EDITOR ~/knowledge/knowledge/runbooks/meu-runbook.md
ks index
ks stats
```

Regras de conteúdo:

- Um assunto por documento, com título `#` na primeira linha (vira o título do resultado).
- Parágrafos curtos; o chunk é de 350 tokens com 50 de sobreposição.
- Nunca inclua segredo, token, dado pessoal, `.env` ou dump.
- Documento acima de 2 MB é ignorado pelo indexador.

Alternativa guiada: rode `/documentar` ao fim de uma sessão. O comando identifica o que merece virar documento, verifica duplicata, propõe caminho e resumo, espera aprovação, escreve, indexa e valida com uma busca.

## Buscar

```bash
ks search "como faço backup do banco?" --top-k 3
```

- `--top-k` vai de 1 a 8; o padrão é 2 (`VECTOR_MEMORY_DEFAULT_TOP_K`).
- Resultados abaixo de `VECTOR_MEMORY_MIN_SCORE` (padrão 0,62) são descartados; `0` desliga o corte.
- Cada trecho volta truncado em 1200 caracteres e o total respeita `VECTOR_MEMORY_MAX_RESULT_TOKENS` (padrão 1200 tokens). Cada item informa `tokens`.
- No máximo 2 trechos por documento; o resto é descartado por deduplicação.
- Cada busca registra uma linha em `.local/retrieval-log.jsonl`. Consulte com `ks log --last 10` ou `ks log --stats`. Desligue com `VECTOR_MEMORY_LOG=0`.
- Pela CLI, cada execução carrega o modelo (~8 s). Pelo MCP é quente (~28 ms).
- Resultado vazio significa: nada indexado, ou nada relevante. Confirme com `ks stats`.
- Score acima de ~0,70 indica aderência real; perto de 0,57 é ruído do corpus.

## Manutenção, FTS e reconstrução

```bash
ks verify            # integridade SQLite + FTS5, modelo e marcadores
ks repair            # reconstrói o FTS5 se estiver inconsistente
ks repair --force    # reconstrói sempre
ks optimize          # compacta o FTS5 e atualiza estatísticas
ks optimize --vacuum # idem + recupera espaço livre no arquivo
ks backup            # backup íntegro via Online Backup API
ks index --prune     # remove do índice documentos que não existem mais
```

- `--prune` só é aceito ao sincronizar `knowledge/` inteira, recursivamente. Nunca use automático.
- Backup fica em `~/knowledge/.local/backups/vector-memory-<timestamp>.db`, com permissão `600`.
- `ks optimize` roda diariamente junto do backup pelo timer `ks-backup.timer`.
- Nunca copie o `.db` aberto: com WAL, a cópia manual sai inconsistente.

## Reindexar do zero ao mudar modelo de embeddings, dimensão ou chunking

```bash
cd ~/knowledge
rm -f .local/vector-memory.db .local/vector-memory.db-wal .local/vector-memory.db-shm
ks index
ks verify
```

Necessário quando muda `VECTOR_MEMORY_MODEL`, `VECTOR_MEMORY_DIMENSION`, `VECTOR_MEMORY_CHUNK_TOKENS` ou `VECTOR_MEMORY_OVERLAP_TOKENS`. Vetores antigos ficam incompatíveis com a configuração nova.

## Quando a busca fica lenta

1. `ks stats` mostra o número de chunks.
2. Até 20 mil chunks, busca quente abaixo de 25 ms é esperado.
3. Acima de 50 mil chunks, avalie `scripts/build_quantization.py --qbits 4` e compare recall e latência com a busca exata antes de ligar `VECTOR_MEMORY_APPROXIMATE_SEARCH=1`.
4. Dois servidores MCP com o mesmo banco competindo por RAM também degradam a latência; mantenha um só.

## Diagnóstico rápido

| Sintoma | Verificação |
|---|---|
| `ks search` retorna `[]` | `ks stats`; `find ~/knowledge/knowledge -type f` |
| `stats` falha | `ks verify`; se o FTS5 estiver inconsistente, `ks repair` |
| `NameError: name 'Path' is not defined` | runtime sem o patch do kit; reinstale o payload e reinicie a sessão |
| Primeira busca lenta (~8 s) | normal: carrega o modelo no processo |
| MCP não responde | `grep "mcp connected" ~/.local/share/opencode/log/opencode.log \| tail -2` |
| Erro de dimensão | modelo e `VECTOR_MEMORY_DIMENSION` divergentes; reindexar do zero |
| Backup ausente | `ks backup` cria `~/knowledge/.local/backups/` |

## Automação

Dois timers de usuário cuidam do rotineiro:

| Timer | O que faz | Frequência |
|---|---|---|
| `ks-index.timer` | `ks index` incremental em `knowledge/` | 5 min |
| `ks-backup.timer` | `ks backup --keep 14` | diário |

```bash
systemctl --user list-timers 'ks-*' --no-pager
systemctl --user start ks-index.service
journalctl --user -u ks-index.service -n 20 --no-pager
```

Indexar sem mudança custa ~3 ms de SQLite e não carrega o modelo. `--prune` não está automatizado de propósito.

## Grafo do projeto (Graphify)

Gerar ou atualizar é o mesmo comando, na raiz do projeto:

```bash
graphify . --no-viz --code-only
```

- `--code-only` usa AST local, sem chave de API e sem enviar código a provedor.
- Sem a flag, projeto com docs/imagem aciona extração semântica por LLM e exige chave; o conteúdo sai da máquina.
- Custo medido: 42 arquivos → ~0,9 s; 4 arquivos → ~0,5 s. Grafo de 1,6 MB no caso maior.
- Grafo defasado = `graphify-out/graph.json` mais antigo que o último commit.
- Consulte com `graphify query "..."`, `graphify path "A" "B"`, `graphify explain "Simbolo"`. Não abra o `graph.json`.

## Atualizar o runtime

O servidor MCP carrega o módulo em memória e não recarrega sozinho. Atualizar `.opencode/knowledge-stack/` com o OpenCode aberto faz o servidor antigo continuar atendendo e reindexar com o chunking velho.

1. Feche o OpenCode, ou encerre os processos `vector_memory.mcp_server`.
2. Atualize os arquivos.
3. `ks index` pela CLI.
4. `ks verify` e confira `chunking_version` em `memory_documents`.
5. Abra o OpenCode de novo.

```bash
.venv/bin/python -c "
import sqlite3; c=sqlite3.connect('.local/vector-memory.db')
print(c.execute('SELECT DISTINCT chunking_version FROM memory_documents').fetchall())"
```

## Atualizar o kit

```bash
cd ~/.local/share/knowledge-stack
sha256sum kit/../archive/opencode-knowledge-stack-kit.zip   # confira antes
python3 kit/scripts/install_project_payload.py --target ~/knowledge --dry-run
python3 kit/scripts/install_project_payload.py --target ~/knowledge
```

Conflitos são preservados por padrão. Só use `--replace-conflicts` depois de confirmar que o arquivo conflitado é versão antiga deste mesmo kit; há backup timestamped antes da troca.
