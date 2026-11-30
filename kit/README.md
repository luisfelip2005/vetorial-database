# OpenCode Knowledge Stack

Kit local para integrar **Graphify + Caveman + memória vetorial SQLite** ao OpenCode, com agentes e skills especialistas e regras essenciais carregadas no início de cada sessão.

## Arquitetura

| Componente | Papel | Onde fica |
|---|---|---|
| Graphify (`Graphify-Labs/graphify`) | Grafo estrutural do código, relações e caminhos | `graphify-out/` no projeto |
| SQLite + SQLite-Vector | Memória semântica de documentação curada | `.local/vector-memory.db` (um arquivo principal) |
| FTS5 | Busca lexical combinada à semântica | Dentro do SQLite |
| `intfloat/multilingual-e5-small` | Embeddings multilíngues locais, 384 dimensões | Cache local do modelo |
| Caveman (`JuliusBrussee/caveman`) | Regras concisas e compressão; roteamento é opcional | Plugin/config do OpenCode |
| OpenCode agents/skills | Especialistas e instruções sob demanda | Configuração global OpenCode |
| `AGENTS.md` global | Boas práticas essenciais por sessão | Diretório global OpenCode |

Graphify e a memória vetorial são complementares: Graphify representa relações estruturais no código; SQLite-Vector recupera documentação por significado. Para localizar símbolo ou string exata, prefira `rg`/LSP. Caveman reduz redundância, mas não substitui recuperação nem garante economia de tokens em todos os provedores.

## Instalação segura (não extraia sobre a raiz do repositório)

O ZIP contém uma pasta raiz `opencode-knowledge-stack-kit/`. Extraia essa pasta dentro do projeto, sem mesclar o conteúdo por cima dos arquivos do projeto. Exemplo:

```text
meu-projeto/
├── README.md                         # seu arquivo, preservado
├── AGENTS.md                         # suas regras, preservadas/mescladas
├── opencode.jsonc                    # sua configuração, preservada/mesclada
└── opencode-knowledge-stack-kit/     # kit extraído aqui
```

Copie **somente o comando de setup** para a pasta `.opencode/commands` do projeto. Linux/macOS:

```bash
mkdir -p .opencode/commands
cp opencode-knowledge-stack-kit/.opencode/commands/setup-knowledge-stack.md .opencode/commands/
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force .opencode/commands | Out-Null
Copy-Item opencode-knowledge-stack-kit/.opencode/commands/setup-knowledge-stack.md .opencode/commands/
```

Abra a raiz de `meu-projeto/` no OpenCode e execute:

```text
/setup-knowledge-stack ./opencode-knowledge-stack-kit
```

O comando foi criado para funcionar antes da instalação dos agentes especialistas. Ele instrui o agente atual a ler `SETUP.md` e seguir o runbook, usando o subagente especialista depois que ele estiver instalado. O instalador do payload copia apenas o runtime para `.opencode/knowledge-stack/`, preserva conflitos e não altera o `.env` do projeto.

Se preferir, abra `SETUP.md` e execute as etapas manualmente. **Não execute `install_project_payload.py` com o diretório do kit como alvo.**

### Windows com Google Antigravity

O kit também instala o runtime em Windows x64 sem OpenCode. O host é o Antigravity, e a memória é exposta por MCP stdio local:

- Runbook completo e executável pelo agente: `SETUP-WINDOWS-ANTIGRAVITY.md` na raiz do bundle, ou `prompts/SETUP-WINDOWS-ANTIGRAVITY.md` no repositório.
- Registro do MCP com backup e merge: `python scripts\install_antigravity_mcp.py --project-root %USERPROFILE%\knowledge --scope global` (ou `--scope workspace`).
- Regras `AGENTS.md` e skill `.agents\skills\vector-memory`: `python scripts\install_antigravity_rules.py --project-root %USERPROFILE%\knowledge`.
- Operação diária: `bin\ks.cmd index|search|health|verify|backup`.
- Automação: Task Scheduler opcional (`schtasks`), sem administrador e sem serviço.

Nunca registre os escopos global e workspace ao mesmo tempo. O texto recuperado entra no contexto do modelo do Antigravity; não indexe dado que não possa ir ao provedor aprovado.

Extras opcionais no Passo 11 do runbook, com aprovação explícita:

- Graphify `0.9.123` com `--code-only` (grafo local por AST, sem LLM). Use `bin\graphify-company.cmd` no Windows ou `tools/graphify-company` no Linux/macOS: o wrapper bloqueia `install`/`add`/`clone`/`provider` e força `GRAPHIFY_BACKEND=none`.
- Caveman somente com três skills de estilo vendorizadas e verificadas (sem `npx`, plugin, roteamento, compress ou gateway).

## O que é instalado

### Agentes
- `knowledge-stack-architect`: escolhe corretamente entre Graphify, memória vetorial, `rg`/LSP e Caveman.
- `graphify-expert`: especialista em consultas estruturais, caminhos, dependências e impacto.
- `vector-memory-expert`: especialista em SQLite-Vector, FTS5, embeddings, RAG, qualidade e backups.
- `caveman-expert`: especialista em integração, modos, diagnóstico e medição de compressão.
- `knowledge-stack-setup`: operador de instalação e validação.

### Skills
- `graphify-usage`
- `vector-memory`
- `caveman-usage`
- `knowledge-retrieval`

### Regras always-on

O setup mescla um bloco compacto em `AGENTS.md` global e no `AGENTS.md` do projeto. O OpenCode carrega essas instruções no início das sessões. As skills detalhadas ficam separadas e são carregadas somente quando relevantes, para não transformar todos os manuais em contexto fixo.

## Pós-instalação da memória

O runtime fica em `.opencode/knowledge-stack/`; a base fica em `.local/vector-memory.db`. O modelo é baixado localmente na primeira indexação ou pesquisa. Configuração dedicada: `.env.knowledge-stack` (não precisa sobrescrever o `.env` principal).

Apenas documentos curados nestas pastas são indexados:

```text
knowledge/
├── architecture/
├── decisions/
├── apis/
└── runbooks/
```

Comandos Linux/macOS:

```bash
# Indexação incremental; somente arquivos suportados dentro de knowledge/
PYTHONPATH=.opencode/knowledge-stack .venv/bin/python -m vector_memory.cli index .
# Depois de apagar/renomear documentos, remova os órfãos do índice
PYTHONPATH=.opencode/knowledge-stack .venv/bin/python -m vector_memory.cli index . --prune

# Busca semântica + lexical
PYTHONPATH=.opencode/knowledge-stack .venv/bin/python -m vector_memory.cli search "Como funciona a autenticação?"

# Estatísticas
PYTHONPATH=.opencode/knowledge-stack .venv/bin/python -m vector_memory.cli stats

# Backup íntegro pelo SQLite Online Backup API
PYTHONPATH=.opencode/knowledge-stack .venv/bin/python .opencode/knowledge-stack/scripts/backup_db.py
```

Windows: use `.venv\Scripts\python.exe` e defina `PYTHONPATH=.opencode/knowledge-stack` no ambiente antes dos comandos.

A configuração MCP `project_memory` é local (stdio) e oferece seis ferramentas: `memory_search`, `memory_get`, `memory_index`, `memory_health`, `memory_warmup` e `memory_stats`. No OpenCode Code Mode padrão, os nomes aparecem agrupados como `project_memory.memory_search`, por exemplo. Não adicione `enabled: true` ao servidor MCP; a ausência de `disabled: true` significa que está habilitado. O modelo aquece em background; `memory_search` em `mode=auto` usa FTS5 enquanto isso.

## Boas práticas de recuperação

1. `rg`/LSP: nomes exatos, strings, símbolos, contratos e erros específicos.
2. Graphify: dependências, relações entre módulos, call paths, arquitetura e impacto de mudanças. Faça queries focadas; não despeje o grafo inteiro.
3. Memória vetorial: decisões duráveis, regras de negócio, explicações e runbooks curados em `knowledge/`.
4. Caveman: concisão e redução de redundância, sem remover código, condições, erros, valores, citações ou ressalvas.
5. Fonte original: indexes são mapas derivados; confirme achados importantes no código ou documento original.

Não indexe segredos, `.env`, credenciais, dados pessoais, bancos, logs, dependências, virtualenv ou artefatos de build. O banco e o grafo são reconstruíveis; o código e os documentos `knowledge/` continuam sendo a fonte da verdade.

## Graphify

Projeto oficial: `Graphify-Labs/graphify`; pacote Python CLI `graphifyy`. Instalação documentada: `uv tool install graphifyy`; integração OpenCode: `graphify install --platform opencode`. O runtime requer Python 3.11.5–3.14. Use `uv` para manter o Graphify isolado do `.venv` da aplicação. Confira `graphify --help`, `graphify query --help`, `graphify path --help` e `graphify explain --help` para a versão instalada. Revise `.graphifyignore` antes de executar `graphify . --no-viz`.

## Caveman

Projeto oficial: `JuliusBrussee/caveman`. O setup usa a release `v5.0.0` consultada em 29/11/2026, ou posterior somente após revisão de changelog. Node >=18 é necessário para instalação/autoativação; alguns recursos de CLI pedem Node >=22.13. Primeiro rode `node installer/install.js --dry-run --only opencode`; só depois execute `node installer/install.js --only opencode`.

O modo padrão recomendado é `caveman`, sem `ultracave`/`megacave`. Instalar o plugin não equivale a rotear tráfego por proxy. **O setup não executa `caveman enable opencode`**: isso pode alterar providers/endpoints e exige consentimento explícito. A compatibilidade de roteamento é limitada aos providers documentados; não presuma suporte ao login GitHub Copilot ou OpenCode Zen.

## Performance, tokens e sustentabilidade

A busca exata é o baseline inicial. Só habilite busca quantizada depois de comparar recall e latência contra a busca exata com dados reais. A quantização pode reduzir custo de busca, mas perde precisão.

A memória não reduz tokens automaticamente. Ela ajuda quando substitui a leitura de documentos longos por poucos trechos relevantes. O modelo de embeddings local evita custo remoto dessa etapa, mas usa CPU/RAM e espaço em disco. Meça input tokens, output tokens, latência, qualidade e retries antes/depois em tarefas comparáveis.

SQLite WAL permite múltiplos leitores e um escritor por vez; não coloque o banco num filesystem de rede. Faça backup pela API Online Backup (`backup_db.py`) e não copie apenas o `.db` enquanto o banco estiver aberto.

## Validação e limitações

O setup deve executar os testes de schema, compilação, `opencode mcp list`, `graphify --version`, `caveman doctor opencode` e `vector_memory.cli stats` quando disponíveis. A extensão nativa e o modelo dependem do sistema operacional, arquitetura, internet e disponibilidade do wheel. Reporte separadamente o que foi instalado e o que foi testado de ponta a ponta.

## Projetos upstream

- Graphify: https://github.com/Graphify-Labs/graphify
- Caveman: https://github.com/JuliusBrussee/caveman
- SQLite-Vector: https://github.com/sqliteai/sqlite-vector
- E5: https://huggingface.co/intfloat/multilingual-e5-small
- OpenCode: https://opencode.ai/docs/
