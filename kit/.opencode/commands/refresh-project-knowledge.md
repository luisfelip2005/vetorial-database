---
description: Atualiza o grafo Graphify e indexa somente a documentação curada em knowledge/.
agent: knowledge-stack-setup
subagent: true
---

Atualize o conhecimento local deste projeto com segurança:
1. Revise `.graphifyignore` e confirme que não há segredos, bancos, logs, dependências ou dados privados no escopo.
2. Atualize o grafo usando o comando recomendado pela versão Graphify instalada; se necessário, consulte `graphify --help`.
3. Indexe incrementalmente apenas a pasta `knowledge/` com `python -m vector_memory.cli index .` no ambiente virtual do projeto.
4. Não use `--prune` sem confirmação explícita de sincronização completa.
5. Verifique `python -m vector_memory.cli stats` e resuma alterações/erros.
