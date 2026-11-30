# ADR 001 — Base de conhecimento central em `~/knowledge`

## Status

Aceita em 29/11/2026.

## Contexto

O kit original instala o payload na raiz do projeto aberto no OpenCode. A primeira instalação foi feita em `~/Downloads`, que não é repositório Git, tem cerca de 8 GB de arquivos variados (PDFs pessoais, chaves `.pem`, ISOs, projetos antigos) e serve como área de descarga, não como projeto. Manter ali o venv, o banco e as regras de projeto mistura lixo com conhecimento curado e torna a replicação em outra máquina ambígua.

## Decisão

1. A raiz do projeto do Knowledge Stack é `~/knowledge`, um repositório Git dedicado.
2. O MCP `project_memory` é registrado no config global do OpenCode, com `cwd` ancorado em `~/knowledge` e `command`/`PYTHONPATH` relativos a ele. A memória fica disponível em qualquer workspace.
3. O kit, o runbook de replicação e os backups vivem em `~/.local/share/knowledge-stack/`, fora da raiz do projeto.
4. O venv usa `torch` CPU-only, instalado antes do bootstrap.
5. A busca permanece exata. Quantização fica desligada até existir evidência de que o volume justifica o custo de recall.

## Justificativa

- Separação de responsabilidades: conhecimento curado não se mistura com arquivos baixados.
- Uma base única evita fragmentar decisões entre vários bancos por projeto e permite consultar o mesmo conhecimento de qualquer sessão.
- O `cwd` fixo em `~/knowledge` ancora `command` e `PYTHONPATH`: o caminho não depende do usuário nem do diretório de trabalho da sessão.
- `torch` CPU-only reduz o venv de 5,8 GB para 1,5 GB e o pico de RAM de 1325 MB para 958 MB, sem perda de velocidade relevante: a busca quente fica em dezenas de ms; a carga do modelo foi medida em ~93 s neste host e roda em background no MCP.
- Busca exata é o baseline mensurável; com até 50 mil chunks o custo fica abaixo de 35 ms, então quantização aproximada só adicionaria risco de recall.

## Consequências

- O grafo do Graphify continua sendo por projeto; a memória vetorial é central. São escopos diferentes de propósito.
- Se `~/knowledge` mudar de lugar, é obrigatório atualizar `command`, `cwd` e `PYTHONPATH` em `~/.config/opencode/opencode.json`.
- Projetos de código não ganham memória vetorial própria automaticamente. Para isso, registre um segundo servidor MCP com outro banco, sem reutilizar o nome `project_memory`.
- O primeiro uso em máquina nova exige rede para baixar 471 MB do modelo E5.

## Alternativas descartadas

- **Manter em `~/Downloads`**: mistura arquivos pessoais com o runtime e quebra a replicação.
- **Um banco por projeto**: duplica documentos de arquitetura e decisões que valem para todos os projetos.
- **MCP por projeto com caminho relativo**: funciona, mas exige reconfigurar cada workspace e não compartilha conhecimento.
- **`torch` com CUDA**: 4,3 GB extras de wheels sem GPU utilizada.
- **Quantização TurboQuant agora**: sem volume que justifique, e sem medição de recall comparativo.
