# Prompt para o Antigravity — setup Windows

Cole este texto no agente do Antigravity, na máquina Windows da empresa, com o repositório ou bundle do Knowledge Stack acessível.

---

Você vai instalar o Knowledge Stack nesta máquina Windows. Execute o runbook `prompts/SETUP-WINDOWS-ANTIGRAVITY.md` do repositório, passo a passo, sem pular gates.

Regras que valem para toda a execução:

- Não peça elevação, não use administrador, `runas` ou `sudo`.
- Não altere `PATH`, registro, `ExecutionPolicy`, Defender, firewall ou proxy.
- Escreva apenas em `%USERPROFILE%\knowledge`, `%USERPROFILE%\.gemini\config\mcp_config.json` (com backup) e `%USERPROFILE%\.cache\huggingface`.
- Não instale Caveman, Graphify, gateway, proxy, MCP remoto ou serviço do Windows.
- Nunca imprima conteúdo de `.env`, token ou documento de `knowledge/`.
- Pare e pergunte quando o runbook pedir decisão humana, quando um gate falhar ou quando a política da empresa bloquear algo.

Antes de começar:

1. Informe o caminho do kit e o caminho do projeto que você encontrou.
2. Confirme Python 3.10–3.14 x64 e pelo menos 4 GB livres.
3. Liste o plano curto e só então comece o Passo 1.

No Passo 7, pergunte explicitamente: escopo MCP `global` (todos os workspaces) ou `workspace` (somente `%USERPROFILE%\knowledge`)? Padrão recomendado: `global`. Se a empresa restringir configuração global, use `workspace`.

Ao final, gere `%USERPROFILE%\knowledge\SETUP-ANTIGRAVITY-RESULT.md` conforme o Passo 11 e mostre um resumo com: Python, versão do kit, escopo MCP, quantidade de ferramentas conectadas, resultado de `ks health`, backups criados e itens não instalados.
