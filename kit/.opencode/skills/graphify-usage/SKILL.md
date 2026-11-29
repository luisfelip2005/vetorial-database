---
name: graphify-usage
description: Use Graphify to understand codebase structure, dependencies, call paths, architectural relationships and change impact. Load when questions involve code structure or relationships between symbols/files.
---

# Graphify — operação especializada

## Quando usar
Arquitetura, módulos, dependências, chamadas, fluxos, acoplamento e impacto de mudança. Confirme sempre no código.

## Quando não usar
- Busca literal por nome, regex, valor ou configuração: `rg`/LSP.
- Decisão, regra de negócio, runbook: memória vetorial.
- Versão atual de ferramenta externa: documentação oficial.

## Gerar ou atualizar
```bash
cd <projeto>
graphify . --no-viz --code-only
```

- `--code-only` usa AST local, **não exige chave de API** e não envia código para fora.
- Sem `--code-only`, projetos com docs ou imagens disparam extração semântica por LLM: o conteúdo vai ao provedor configurado e, sem chave, o comando falha com `no LLM API key found`.
- Custo medido: 4 arquivos ≈ 0,5 s; 42 arquivos ≈ 0,9 s (0,64 s com cache). Grafo de 96 KB a 1,6 MB.
- Grafo defasado = `graphify-out/graph.json` mais antigo que o último commit.
- Nunca gere grafo em pasta de downloads ou repositório sem `.graphifyignore` revisado.

## Consultar
```bash
graphify query "onde a autenticação é validada?"
graphify path "HandlerA" "RepositoryB"
graphify explain "ServicoDePagamento"
```
Comece estreito (profundidade e escopo mínimos); expanda só se faltar evidência. Não abra `graph.json` nem `GRAPH_REPORT.md` inteiro.

## Privacidade e confiança
- `.graphifyignore` deve excluir `.env`, chaves, bancos, logs, build, dependências e dados privados.
- O grafo é índice derivado: o arquivo-fonte prevalece.
- Relações inferidas são pistas; valide no código antes de afirmar.
- Não altere configuração global, plugin ou hook sem backup e aprovação.

## Saída
Resuma a relação, cite arquivo/símbolo e separe o que foi confirmado no código do que é inferência do grafo.
