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
ks search "backup" --mode semantic --per-source 3 --source-prefix runbooks/
ks get runbooks/knowledge-stack.md --chunk 2 --neighbors 1
```

- `--top-k` vai de 1 a 8; o padrão é 2 (`VECTOR_MEMORY_DEFAULT_TOP_K`).
- `--mode auto` (padrão) usa semântica quando o modelo está quente; enquanto ele carrega, responde com FTS5 e marca `degraded`. `--mode semantic` espera o modelo; `--mode lexical` nunca usa embeddings.
- `--per-source` controla trechos por documento. Sem a flag, o padrão é 2 e sobe para 3 quando há 1–2 fontes.
- `--source-prefix` restringe a uma pasta (`architecture/`, `runbooks/`).
- `--max-tokens`, `--max-chars` e `--min-score` sobrescrevem o orçamento e o corte.
- Resultados abaixo de `VECTOR_MEMORY_MIN_SCORE` (padrão 0,62) são descartados; `0` desliga o corte. No modo lexical puro o corte híbrido não é aplicado.
- Cada trecho volta com `start_line`/`end_line`, `chunk_index`, `tokens` e `score`.
- `ks get` expande chunks vizinhos sem ler o arquivo cru.
- Cada busca registra `returned_tokens`, `corpus_tokens`, `saved_tokens`, fases (`embed_ms`, `vector_ms`, `lexical_ms`) e `degraded`. Consulte com `ks log --last 10`, `--stats` ou `--report`.
- O MCP aquece o modelo em background. A primeira busca não deve bloquear: em `auto`, cai para FTS5. `ks warmup` e `memory_warmup` carregam sob demanda.
- Resultado vazio significa: nada indexado, ou nada relevante. Confirme com `ks health` e `ks stats`.
- Score acima de ~0,70 indica aderência real; perto de 0,57 é ruído do corpus.

## Manutenção, FTS e reconstrução

```bash
ks verify            # integridade SQLite + FTS5, modelo e marcadores
ks health            # diagnóstico JSON: modelo, chunking, tokens e stale docs
ks warmup            # carrega o modelo no processo atual
ks repair            # reconstrói o FTS5 se estiver inconsistente
ks repair --force    # reconstrói sempre
ks optimize          # compacta o FTS5 e atualiza estatísticas
ks optimize --vacuum # idem + recupera espaço livre no arquivo
ks backup            # backup íntegro via Online Backup API
ks index --prune     # remove do índice documentos que não existem mais
ks index --dry-run   # mostra o que mudaria sem carregar embeddings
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

1. `ks stats` mostra chunks, tokens e `model_ready`.
2. `ks health` mostra fases e problemas de integridade/modelo/chunking.
3. Busca quente abaixo de 100 ms é esperada neste corpus. O gargalo real é o primeiro carregamento (~90 s neste host), que o MCP faz em background.
4. Se `degraded=true` aparecer em muitas buscas, o modelo não está aquecendo; confira `ks warmup` e os logs do MCP.
5. Acima de 50 mil chunks, avalie `scripts/build_quantization.py --qbits 4` e compare recall e latência com a busca exata antes de ligar `VECTOR_MEMORY_APPROXIMATE_SEARCH=1`.
6. Dois servidores MCP com o mesmo banco competindo por RAM também degradam a latência; mantenha um só.

## Diagnóstico rápido

| Sintoma | Verificação |
|---|---|
| `ks search` retorna `[]` | `ks stats`; `find ~/knowledge/knowledge -type f` |
| `stats` falha | `ks verify`; se o FTS5 estiver inconsistente, `ks repair` |
| `NameError: name 'Path' is not defined` | runtime sem o patch do kit; reinstale o payload e reinicie a sessão |
| Primeira busca lenta (~90 s) | normal no CLI: carrega o modelo; no MCP roda em background |
| `degraded=true` | modelo ainda aquecendo; `ks warmup` ou aguarde o MCP |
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

Indexar sem mudança custa ~3 ms de SQLite e não carrega o modelo. Ao editar um arquivo, só os chunks alterados são re-embeddados; chunks idênticos reaproveitam o vetor guardado (`reused_chunks` no JSON). `--prune` continua manual de propósito: o `ks health` denuncia documentos sem arquivo em `knowledge/`, então rode `ks index --prune` depois de remover ou renomear em lote. Prune com `knowledge/` vazio aborta em vez de zerar o índice.

### Windows com Google Antigravity

Não há systemd no Windows. O mesmo runtime roda com Python do venv e MCP stdio:

- Config MCP: `%USERPROFILE%\.gemini\config\mcp_config.json` (global) ou `<projeto>\.agents\mcp_config.json` (workspace).
- Regras: `AGENTS.md` na raiz do projeto. Skill: `.agents\skills\vector-memory\SKILL.md`.
- Operação: `bin\ks.cmd index|search|health|verify|backup`.
- Automação opcional: Task Scheduler (`schtasks`), tarefas do usuário, sem administrador.
- Runbook e prompt: `prompts/SETUP-WINDOWS-ANTIGRAVITY.md` e `prompts/ANTIGRAVITY-WINDOWS-PROMPT.md`.
- Extras opcionais, com aprovação: Graphify `0.9.123` com `--code-only` (sem LLM), via `bin\graphify-company.cmd`, e Caveman apenas com três skills vendorizadas (sem npx/plugin/roteamento).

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
