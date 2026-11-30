---
name: graphify
description: Gera ou atualiza o grafo Graphify local com AST, sem LLM, usando o wrapper corporativo.
---

# Workflow: graphify (modo corporativo)

1. Rode a extração com o wrapper seguro:
   - Windows: `bin\graphify-company.cmd .`
   - Linux/macOS: `tools/graphify-company .`
2. O wrapper força `--code-only --no-viz` e `GRAPHIFY_BACKEND=none`. Não remova essas proteções.
3. Para atualizar após mudanças de código: `bin\graphify-company.cmd update .`.
4. Para consultar: `query`, `path`, `explain` ou `section` pelo mesmo wrapper.
5. Confirme no código-fonte antes de citar qualquer detalhe.

Proibido: pipeline completo, extração semântica, `add`, `clone`, `provider`, `install`, `mcp`, `--postgres`, `--google-workspace` e push para Neo4j/FalkorDB.
