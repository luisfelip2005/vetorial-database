# Relatório de validação

Data: 2026-11-30. Escopo: instalação local em `~/knowledge`, OpenCode 2.4.3, Graphify 0.9.123, Caveman v5.0.0.

## O que foi testado e como

| Verificação | Resultado | Evidência |
|---|---|---|
| Runtime compila | OK | `python -m compileall -q runtime/vector_memory runtime/scripts` |
| Integridade SQLite | OK | `PRAGMA integrity_check` = `ok` |
| Linhas por chunk | OK | `start_line`/`end_line` após reindex v6 |
| Dry-run de indexação | OK | `ks index --dry-run` = 4 documentos pendentes |
| Telemetria de tokens | OK | log grava `returned_tokens`, `corpus_tokens`, `saved_tokens` |
| Integridade FTS5 | OK | `INSERT INTO memory_chunks_fts(...) VALUES('integrity-check')` = `ok` |
| Marcador `fts_ready` | presente | `memory_metadata` |
| Modelo × dimensão | coerentes | `intfloat/multilingual-e5-small`, 384 |
| Indexação | 4 documentos, 31 chunks, 7.603 tokens | `ks stats` |
| Busca com `k=2` | 9/9 documentos corretos | avaliação manual com 9 perguntas + 1 fora do corpus |
| Pergunta fora do corpus | 0 resultados | corte `MIN_SCORE=0.62` |
| Backup + restauração | restaurado em `/tmp`, `integrity_check ok`, contagens batem | `ks backup`, cópia testada |
| Busca quente p50 | 33–96 ms | processo quente; 39 ms em benchmark direto |
| Busca a frio | ~93 s | carga PyTorch/modelo; MCP pré-carrega em background |
| Busca lexical durante warmup | 18–240 ms | `mode=auto` com fallback FTS5 |
| MCP stdio | 6 ferramentas | smoke test após reiniciar o servidor |
| Timers systemd | ativos, sem falhas | `systemctl --user list-timers 'ks-*'` |
| Permissões | `700` em `.local`, `600` em banco/backup/env | `stat` |
| Scan de segredos | nenhum achado | grep por chaves/segredos em `kit/`, plugins, configs |
| Bundle | SHA-256 confere e extrai limpo | `sha256sum -c`, extração em `/tmp` |
| Instaladores Antigravity | merge, backup, idempotência e conflito preservados | `kit/tests/test_antigravity_setup.py` (7 testes) |
| `ks.py` portátil | `path` e `health` corretos | execução em Linux apontando para `~/knowledge` |

## Segurança corporativa

| Verificação | Resultado | Evidência |
|---|---|---|
| Wrapper Graphify bloqueia subcomandos de rede/instalação | OK | `tools/graphify_company.py` + `kit/tests/test_antigravity_setup.py` |
| Extração forçada para `--code-only --no-viz` | OK | guard injeta as flags e `GRAPHIFY_BACKEND=none` |
| Backend semântico não auto-selecionado | OK | `GRAPHIFY_BACKEND=none` no wrapper; teste com `AWS_DEFAULT_REGION` reproduziu o risco antes do wrapper |
| Skills Caveman vendorizadas e verificadas | OK | 3 SKILL.md em `kit/templates/caveman`, SHA-256 conferido pelo instalador |
| Sem `npx` no setup Windows | OK | `install_antigravity_caveman.py` copia do kit |
| Índice bloqueia nome/conteúdo de segredo | OK | `.env` e chave AKIA ignorados com motivo no dry-run |

## Windows e Antigravity

Não executado neste host Linux. O que foi validado:

- Scripts `install_antigravity_mcp.py` e `install_antigravity_rules.py`: merge preservando servidores existentes, backup com timestamp, dry-run, aborto em JSON inválido, marcadores incompletos e idempotência.
- `tools/ks.py`: resolve `KS_ROOT`, escolhe `Scripts\python.exe` ou `bin/python`, chama o CLI e devolve o código de saída.
- Runtime: lock de indexação com `msvcrt` no Windows, `chmod` tolerante a falha, wheel `sqliteai-vector` win_amd64 disponível, `torch` com wheel cp314 win_amd64.

Pendente no host Windows: criação de venv, download do modelo, registro do MCP no Antigravity e chamada real das seis ferramentas. O runbook `prompts/SETUP-WINDOWS-ANTIGRAVITY.md` cobre esses gates.

## Avaliação de recuperação

9 perguntas documentais + 1 sem resposta no corpus:

| top_k | acerto | tokens médios |
|---|---|---|
| 1 | 7–8/9 | ~230 |
| **2 (padrão)** | **9/9** | **~490** |
| 3 | 9/9 | ~750 |
| 4 | 9/9 | ~855 |

Pergunta fora do corpus: 0 resultados em todos os `k`.

## Limitações conhecidas

- Amostra de 9 perguntas, escrita pelo mesmo autor dos documentos. O 9/9 é otimista.
- `MIN_SCORE=0.62` foi calibrado neste corpus; em corpus novo, baixar para `0` se um resultado válido desaparecer.
- `ks search --mode semantic` pela CLI paga ~93 s de carga no primeiro processo; `mode=auto` cai para FTS5. O MCP pré-carrega em background.
- Quantização aproximada desligada; sem benchmark de recall.
- Grafo do Graphify não foi gerado para os projetos do usuário (é por projeto).
- Caveman opera em modo estilo; proxy/engine/roteamento não instalados.
- `opencode mcp list` retorna falso negativo neste build; a prova é o log `mcp connected`.

## Reprodução

```bash
cd ~/knowledge-stack
bash -n tools/ks
python3 -m compileall -q runtime/vector_memory runtime/scripts
PYTHONPATH=kit ~/knowledge/.venv/bin/python -m unittest discover -s kit/tests -p "test_*.py" -v
ks health
ks index --dry-run
```

Instalação completa: `prompts/SETUP_DESKTOP.md`.
