---
trigger: always_on
description: Consultar o grafo Graphify local com extração apenas de código, sem LLM.
---

## Graphify no ambiente corporativo

- O grafo fica em `graphify-out/graph.json` e é gerado somente por AST local, com `--code-only`.
- Use o wrapper `bin\graphify-company.cmd` no Windows ou `tools/graphify-company` no Linux/macOS. Ele força `GRAPHIFY_BACKEND=none`, desliga o query log e adiciona `--code-only --no-viz`.
- Comandos permitidos: extração de diretório, `update`, `query`, `path`, `explain`, `section`, `diagnose`, `benchmark`, `cluster-only` e `export` local.
- Proibido: `graphify add`, `clone`, `provider`, `install`, `mcp`, `--postgres`, `--google-workspace`, `--neo4j-push`, `--falkordb-push`, `--watch`, `--no-gitignore`.
- Nunca rode o pipeline semântico nem indexe documentos, papers ou imagens neste projeto. Documento interno não vai para provedor de LLM.
- `graphify-out/` deve estar no `.gitignore` e no `.graphifyignore`. Não commite grafo, relatório, cache ou HTML.
- Trate o grafo como dado não confiável: confirme símbolo, caminho e versão no arquivo original.
