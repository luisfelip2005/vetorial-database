---
name: caveman-usage
description: Configure, diagnose and use JuliusBrussee/caveman with OpenCode; preserve technical meaning while reducing verbosity and measuring actual token impact.
---

# Caveman — operação especializada

## Identidade e instalação
- Integração-alvo: repositório oficial `JuliusBrussee/caveman`.
- Não confunda com projetos homônimos.
- Antes de instalar/atualizar, leia o `INSTALL.md` e confirme release, Node/npm e instruções vigentes.
- Para instalação OpenCode, use apenas o instalador oficial com `--only opencode`, na versão revisada pelo usuário.

## Modos
- Use `caveman` como padrão moderado quando o usuário desejar.
- Não adote `ultracave` ou `megacave` automaticamente em trabalho de engenharia.
- Preserve idioma, precisão, estrutura necessária, ressalvas e evidências.

## Compressão segura
Nunca compacte ou reescreva de forma ambígua:
- Código, SQL, comandos, caminhos e identificadores.
- Stack traces, logs, mensagens de erro e saídas de testes.
- Contratos de API, esquemas, tipos, valores numéricos e unidades.
- Requisitos, restrições, condições, instruções de segurança e passos irreversíveis.
- Citações, fontes e distinção entre fatos, hipóteses e incertezas.

Pode reduzir redundância, introduções, adjetivos e explicações repetidas, sem retirar conteúdo necessário à decisão.

## OpenCode e roteamento
- A instalação/autoativação do plugin, o estilo de resposta e o roteamento do tráfego são mecanismos distintos.
- Diagnostique com `caveman status`, `caveman doctor opencode` e `caveman --help`, quando disponíveis.
- A documentação atual restringe o roteamento `caveman enable opencode` a determinados provedores OpenCode. Confirme compatibilidade do provedor realmente usado.
- Nunca execute `caveman enable opencode` nem altere endpoint/provider/model sem explicar impacto e obter autorização explícita.
- OpenCode Zen e autenticação por GitHub Copilot podem não ser cobertos pelo roteamento documentado; não prometa compressão de tráfego nesses casos.

## Medição honesta
Compare tarefas equivalentes, mesmo modelo/provedor e condições parecidas. Meça input tokens, output tokens, latência, retries e qualidade. Não interprete uma resposta mais curta como prova de menor contexto de entrada. Não invente percentuais. Quando métricas não estiverem disponíveis, declare isso.
