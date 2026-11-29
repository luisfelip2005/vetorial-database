---
description: Instala Graphify, Caveman e memória vetorial SQLite no OpenCode; executa o setup seguro do kit indicado.
---

Configure o Knowledge Stack para o projeto atual.

O caminho do kit foi informado em `$ARGUMENTS`. Se estiver vazio, use `./opencode-knowledge-stack-kit`. Resolva o caminho absoluto e confirme que contém `README.md`, `SETUP.md`, `scripts/install_project_payload.py` e `.opencode/agents/knowledge-stack-setup.md`. Se não encontrar, pare e explique como corrigir o caminho.

Antes de executar, leia o `README.md`, `SETUP.md` e o agente `knowledge-stack-setup.md` do kit. Siga o runbook completo e as salvaguardas. Este comando precisa funcionar mesmo antes do agente especialista ser instalado; portanto, execute o procedimento diretamente com as instruções do runbook.

Regras obrigatórias:
- Trabalhe na raiz do projeto OpenCode atual, nunca na pasta do kit.
- Faça preflight e apresente um plano curto antes de alterações.
- Faça dry-run dos instaladores quando disponível e backups timestamped de cada configuração existente.
- Instale o payload em `.opencode/knowledge-stack/` usando o instalador do kit; não copie o kit por cima da raiz do projeto.
- Preserve `README.md`, `.env`, `opencode.json/jsonc`, `AGENTS.md`, `.gitignore`, `.graphifyignore` e configurações preexistentes. Mescle apenas os blocos com marcadores e a entrada MCP `project_memory`.
- Instale Graphify oficial `Graphify-Labs/graphify` e Caveman oficial `JuliusBrussee/caveman`, seguindo as versões/requisitos no runbook. Não instale projetos homônimos.
- Não execute `caveman enable opencode`; não altere providers, endpoints, modelos ou API keys.
- Não indexe o repositório inteiro na memória vetorial. Revise os ignores e indexe somente documentos aprovados em `knowledge/`.
- Instale agentes/skills/comandos globais sem sobrescrever conflitos desconhecidos.
- Mescle regras compactas em `AGENTS.md` global e no `AGENTS.md` do projeto para carregar as boas práticas no início de toda sessão.
- Mantenha as skills detalhadas lazy-loaded, reduzindo o custo fixo do contexto.
- Execute as validações possíveis. Diferencie claramente instalação concluída de componentes que não puderam ser testados.

No relatório final, apresente caminhos, versões, backups, testes, pendências e comandos para indexar, pesquisar e atualizar a memória.
