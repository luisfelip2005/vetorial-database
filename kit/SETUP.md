# SETUP — runbook de instalação do Knowledge Stack

Este runbook é executado pelo comando `/setup-knowledge-stack <caminho-do-kit>`. Ele foi escrito para operar mesmo antes de os agentes especialistas terem sido instalados.

## Resultado esperado

- Graphify oficial e integração OpenCode, com grafo do projeto e `.graphifyignore` seguro.
- Caveman oficial para OpenCode, modo moderado, sem alterar roteamento/provider.
- Memória local SQLite + SQLite-Vector + FTS5, embeddings multilíngues locais e MCP stdio.
- Agentes e skills especializados globais.
- Regras compactas no `AGENTS.md` global e no `AGENTS.md` do projeto, carregadas no início de cada sessão.

## 0. Identifique caminhos e requisitos

> Windows com Google Antigravity: use o runbook `SETUP-WINDOWS-ANTIGRAVITY.md` (raiz do bundle) ou `prompts/SETUP-WINDOWS-ANTIGRAVITY.md` no repositório. Este runbook cobre Linux/macOS com OpenCode.

1. `KIT_ROOT` é o argumento do slash command (padrão `./opencode-knowledge-stack-kit`); `PROJECT_ROOT` é o diretório do projeto aberto no OpenCode. Não confunda os dois.
2. Confirme a raiz Git e inspecione os arquivos existentes sem imprimir segredos. Faça plano curto.
3. Requisitos: Python >=3.10 para o runtime vetorial; Python 3.11.5–3.14 para o Graphify atual; Node >=18 para instalação Caveman; Node >=22.13 para recursos CLI que exijam essa versão; Git e OpenCode. `uv` é recomendado para isolar Graphify.
4. Faça backups timestamped de arquivos existentes antes de qualquer alteração. Nunca sobrescreva `.env`, JSONC, `AGENTS.md`, `.gitignore`, `.graphifyignore` ou arquivos de configuração Caveman sem backup e merge.

## 1. Instale o payload em subdiretório próprio

```bash
python "$KIT_ROOT/scripts/install_project_payload.py" --target "$PROJECT_ROOT" --dry-run
python "$KIT_ROOT/scripts/install_project_payload.py" --target "$PROJECT_ROOT"
```

O instalador cria `.opencode/knowledge-stack/`, `.local/`, `knowledge/{architecture,decisions,apis,runbooks}/`, `.env.knowledge-stack.example` e mescla blocos de ignore. O runtime é isolado dentro de `.opencode/knowledge-stack/`. Conflitos são preservados por padrão. Use `--replace-conflicts` somente após verificar que são versões antigas deste kit; há backup antes de substituir.

## 2. Instale runtime Python

Execute na raiz do projeto:

```bash
python .opencode/knowledge-stack/scripts/bootstrap_local.py
```

O bootstrap cria `.venv`, instala dependências sem modificar o Python global e cria `.env.knowledge-stack` se ausente. O modelo E5 será baixado em cache no primeiro uso. Em Windows use `py`/`python` e o venv `Scripts`.

## 3. Configure MCP no OpenCode

Mescle `mcp.servers.project_memory` do `opencode.mcp.example.jsonc` para o `opencode.json` ou `opencode.jsonc` do projeto. Preserve todos os outros blocos e comentários. `command` usa `.venv/bin/python` (Linux/macOS) ou `.venv\Scripts\python.exe` (Windows), `cwd: "."`, `environment.PYTHONPATH: ".opencode/knowledge-stack"`. Mantenha timeout startup 180000, catalog 30000, execution 180000. Não adicione `enabled: true`; deixe habilitado por padrão e use `disabled:true` somente quando quiser desligar.

No Code Mode padrão, ferramentas MCP são agrupadas: `project_memory.memory_search`, `project_memory.memory_get`, `project_memory.memory_index`, `project_memory.memory_health`, `project_memory.memory_warmup`, `project_memory.memory_stats`. Não desligue Code Mode para este kit.

## 4. Instale Graphify oficial

Repo: `Graphify-Labs/graphify`; pacote CLI PyPI: `graphifyy`.

```bash
uv tool install graphifyy
graphify --version
graphify install --help
graphify install --platform opencode
```

Use Python 3.12 isolado quando necessário: `uv python install 3.12` e `uv tool install --python 3.12 graphifyy`. Não invente flags extras. Revise `.graphifyignore` antes de executar: `graphify . --no-viz`. Em seguida use `graphify query`, `graphify path` e `graphify explain` com argumentos confirmados em `--help`. Não descarregue o grafo inteiro no contexto.

## 5. Instale Caveman oficial

Repo: `JuliusBrussee/caveman`. A tag `v5.0.0` foi conferida em 29/11/2026; confira releases mais recentes e changelog antes da instalação se houver update. Clone em cache/ferramentas do usuário, nunca dentro do código do projeto:

```bash
git clone --depth 1 --branch v5.0.0 https://github.com/JuliusBrussee/caveman.git <diretorio-cache>/caveman-v5
cd <diretorio-cache>/caveman-v5
node installer/install.js --dry-run --only opencode
node installer/install.js --only opencode
```

Revise o dry-run antes da instalação. Mescle `defaultMode: "caveman"` no config Caveman sem apagar propriedades existentes. Modo padrão moderado; não usar ultra/megacave. Execute `caveman doctor opencode` e `caveman status` quando disponíveis. **Não execute `caveman enable opencode`** sem consentimento explícito, pois altera o roteamento e pode afetar provider/endpoint/modelo.

## 6. Instale agentes, skills e regras por sessão

```bash
python "$KIT_ROOT/scripts/install_opencode_rules.py" --dry-run
python "$KIT_ROOT/scripts/install_opencode_rules.py"
```

O instalador coloca agentes, skills e comandos no diretório global OpenCode (respeitando `OPENCODE_CONFIG_DIR`, `XDG_CONFIG_HOME`, `%APPDATA%` ou padrão do SO). Mescla blocos delimitados em `AGENTS.md` global e de projeto com backup. Conflitos de arquivos de agentes/skills/comandos são preservados; revise antes de usar `--replace-conflicts`.

O `AGENTS.md` global guarda somente as regras essenciais. OpenCode lê esse arquivo no início das sessões. Skills maiores ficam em `.opencode/skills/` e são carregadas sob demanda.

## 7. Valide e indexe apenas conteúdo curado

```bash
python -m compileall -q .opencode/knowledge-stack/vector_memory .opencode/knowledge-stack/scripts
PYTHONPATH=.opencode/knowledge-stack .venv/bin/python -m vector_memory.cli stats
opencode mcp list
graphify --version
caveman doctor opencode
```

Teste schema/FTS5 e helpers com `python -m unittest discover -s kit/tests -p "test_*.py" -v`. A busca real só está comprovada depois de carregar a extensão nativa, baixar o embedding e executar uma pesquisa. Se não houver documentos em `knowledge/`, não indexe nada. Quando o usuário inserir conteúdo aprovado:

```bash
PYTHONPATH=.opencode/knowledge-stack .venv/bin/python -m vector_memory.cli index .
PYTHONPATH=.opencode/knowledge-stack .venv/bin/python -m vector_memory.cli search "pergunta"
```

Não execute `--prune` automaticamente. Nunca indexe segredos, dados pessoais, `.env`, logs, banco, cache, build, dependências ou código inteiro.

## 8. Relatório final

Informe versões e caminhos, alterações feitas, backups, testes que passaram/falharam, integrações ativas e ações manuais restantes. Diferencie instalado, configurado e testado. Não alegue que a busca vetorial ou MCP funcionam se não executou teste ponta a ponta.
