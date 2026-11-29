# Relatório de validação

Data: 2026-11-29. Escopo: instalação local em `~/knowledge`, OpenCode 2.4.2, Graphify 0.9.123, Caveman v5.0.0.

## O que foi testado e como

| Verificação | Resultado | Evidência |
|---|---|---|
| Runtime compila | OK | `python -m compileall -q runtime/vector_memory runtime/scripts` |
| Integridade SQLite | OK | `PRAGMA integrity_check` = `ok` |
| Integridade FTS5 | OK | `INSERT INTO memory_chunks_fts(...) VALUES('integrity-check')` = `ok` |
| Marcador `fts_ready` | presente | `memory_metadata` |
| Modelo × dimensão | coerentes | `intfloat/multilingual-e5-small`, 384 |
| Indexação | 3 documentos, 19 chunks | `ks stats` |
| Busca com `k=2` | 9/9 documentos corretos | avaliação manual com 9 perguntas + 1 fora do corpus |
| Pergunta fora do corpus | 0 resultados | corte `MIN_SCORE=0.62` |
| Backup + restauração | restaurado em `/tmp`, `integrity_check ok`, contagens batem | `ks backup`, cópia testada |
| Busca quente p50 | 25,5 ms | 10 execuções em processo quente |
| Busca a frio | ~7,8 s | carga do modelo por processo |
| Index sem mudanças | 6,9 ms | benchmark |
| MCP stdio | 3 ferramentas, `mcp connected tools=3` | smoke test + log do OpenCode |
| Timers systemd | ativos, sem falhas | `systemctl --user list-timers 'ks-*'` |
| Permissões | `700` em `.local`, `600` em banco/backup/env | `stat` |
| Scan de segredos | nenhum achado | grep por chaves/segredos em `kit/`, plugins, configs |
| Bundle | SHA-256 confere e extrai limpo | `sha256sum -c`, extração em `/tmp` |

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
- `ks search` pela CLI paga ~8 s de carga do modelo por processo; pelo MCP fica quente.
- Quantização aproximada desligada; sem benchmark de recall.
- Grafo do Graphify não foi gerado para os projetos do usuário (é por projeto).
- Caveman opera em modo estilo; proxy/engine/roteamento não instalados.
- `opencode mcp list` retorna falso negativo neste build; a prova é o log `mcp connected`.

## Reprodução

```bash
cd ~/knowledge-stack
sha256sum -c bundle/knowledge-stack-bundle-20261129.tar.gz.sha256
bash -n tools/ks
python3 -m compileall -q runtime/vector_memory runtime/scripts
```

Instalação completa: `prompts/SETUP_DESKTOP.md`.
