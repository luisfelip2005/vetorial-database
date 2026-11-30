# SETUP — Knowledge Stack no Windows com Google Antigravity

Runbook executado pelo agente do Antigravity em uma estação Windows da empresa. Cada passo tem um gate. Não avance com gate vermelho.

## Contrato de execução

Regras obrigatórias para quem executa este runbook:

1. Não peça elevação. Não use `runas`, `sudo`, `Start-Process -Verb RunAs`, nem administrador.
2. Não altere `PATH`, registro do Windows, `ExecutionPolicy`, Defender, firewall, proxy do sistema ou variáveis de ambiente globais.
3. Escreva somente em:
   - `%USERPROFILE%\knowledge` (projeto, banco, venv, documentos)
   - `%USERPROFILE%\.gemini\config\mcp_config.json` (config MCP, com backup)
   - `%USERPROFILE%\.cache\huggingface` (cache do modelo)
   - pasta do kit, somente leitura
4. Faça backup antes de qualquer arquivo existente. Nunca sobrescreva `AGENTS.md` ou `mcp_config.json` sem o backup que os scripts já criam.
5. Não instale Caveman, Graphify, gateway, proxy, MCP remoto, serviço do Windows nem driver fora do Passo 11 opcional, que exige aprovação explícita. Este setup base é local: SQLite + modelo E5 em CPU + MCP stdio.
6. Nunca imprima conteúdo de `.env`, token, credencial, log ou documento de `knowledge/`. Não envie `knowledge/` para serviço externo. O único destino do texto recuperado é o modelo do próprio Antigravity.
7. Pare e peça decisão humana quando: Python 3.10–3.14 x64 ausente, disco livre abaixo de 4 GB, proxy bloquear PyPI/HuggingFace, `mcp_config.json` inválido, política da empresa proibir MCP ou modelo externo, ou qualquer saída inesperada.
8. Não use `--force`, `--replace-conflicts` ou `--replace` sem revisar a diferença antes.
9. Rode um bloco por vez. Cole a saída resumida e valide o gate antes do próximo bloco.

## Variáveis do setup

Confirme e ajuste antes de rodar:

```powershell
$ProjectRoot = Join-Path $env:USERPROFILE 'knowledge'
$KitRoot = (Resolve-Path '.\kit' -ErrorAction SilentlyContinue).Path
if (-not $KitRoot) { $KitRoot = (Resolve-Path '.\knowledge-stack\kit' -ErrorAction SilentlyContinue).Path }
if (-not $KitRoot) { throw 'Kit não encontrado. Informe o caminho da pasta kit do repositório ou bundle.' }
$McpGlobal = Join-Path $env:USERPROFILE '.gemini\config\mcp_config.json'
$McpWorkspace = Join-Path $ProjectRoot '.agents\mcp_config.json'
$KitRoot
```

Se o usuário informou outro caminho para o kit ou para o projeto, use o caminho informado e registre no relatório final.

## Pré-requisitos corporativos (Antigravity homologado)

Antigravity enterprise tem política central. Confirme estes quatro pontos antes do Passo 1; sem eles o código local não resolve.

1. **MCP habilitado e permitido.** Em Gemini Enterprise, o padrão é MCP **desabilitado**. O administrador precisa ativar `MCP servers` e incluir o servidor na allowlist. A allowlist pode sobrescrever `command` e `args`; ela não aceita `env` nem `cwd`. Por isso o setup instala `bin\mcp_entry.py`, que fixa cwd, PYTHONPATH e cache por conta própria.
2. **Rede.** Libere `pypi.org`, `files.pythonhosted.org`, `huggingface.co`, `cdn-lfs.huggingface.co`, `cdn-lfs.hf.co` e o host do `uv`. Sem isso, venv e modelo E5 não baixam. Se houver proxy, use o proxy da empresa; não desative TLS.
3. **Acesso a arquivo fora do workspace.** A política enterprise pode negar leitura fora da pasta do projeto. Mantenha projeto, kit e cache dentro do workspace: `%USERPROFILE%\knowledge`. Se o kit estiver fora, copie para `%USERPROFILE%\knowledge\kit-src` com aprovação.
4. **Sandbox e aprovação.** Com `Default`/`Request Review`, comandos que precisam de rede pedem aprovação. O processo MCP roda no host, fora do sandbox. Nunca use `Turbo`.

Allowlist para o administrador (ajuste o usuário):

```json
{
  "mcpServers": {
    "local_servers": [
      {
        "id": "project_memory",
        "command": "C:\\Users\\<usuario>\\knowledge\\.venv\\Scripts\\python.exe",
        "args": ["C:\\Users\\<usuario>\\knowledge\\bin\\mcp_entry.py"]
      }
    ]
  }
}
```

Se MCP continuar bloqueado, o fallback é operar a memória pela CLI `bin\ks.cmd`; as ferramentas `memory_*` não aparecem no Antigravity. Graphify e as skills Caveman continuam funcionando.

## Passo 1 — Pré-checagem

```powershell
[Environment]::Is64BitOperatingSystem
py -0p
Get-PSDrive C | Select-Object Used,Free
Test-Path (Join-Path $KitRoot 'scripts\install_project_payload.py')
Test-Path (Join-Path $KitRoot 'scripts\bootstrap_local.py')
```

Gate:
- Windows x64.
- Uma versão entre Python 3.10 e 3.14, x64. Prefira 3.13; aceite 3.12, 3.14, 3.11 ou 3.10.
- Pelo menos 4 GB livres.
- Os dois scripts existem.

Escolha o executável e registre:

```powershell
# Troque 3.13 pela versão encontrada, se necessário.
$PythonExe = (py -3.13 -c "import sys; print(sys.executable)").Trim()
$PythonExe
$PythonExe = $PythonExe.Trim('"')
& $PythonExe -c "import sys, platform; print(sys.version); print(platform.machine())"
```

Se `py` não existir, use `python` e confirme `python -c "import sys; print(sys.version)"`. Se a versão for 32 bits (`x86`), pare.

## Passo 2 — Instalar o payload do runtime

```powershell
New-Item -ItemType Directory -Force $ProjectRoot | Out-Null
& $PythonExe (Join-Path $KitRoot 'scripts\install_project_payload.py') --target $ProjectRoot --dry-run
```

Revise a saída. Depois:

```powershell
& $PythonExe (Join-Path $KitRoot 'scripts\install_project_payload.py') --target $ProjectRoot
```

Gate: existe `$ProjectRoot\.opencode\knowledge-stack\vector_memory\__init__.py`. Nenhum conflito inesperado foi sobrescrito.

## Passo 3 — Criar venv e dependências

```powershell
Push-Location $ProjectRoot
& $PythonExe (Join-Path $KitRoot 'scripts\bootstrap_local.py')
$BootstrapExit = $LASTEXITCODE
Pop-Location
$BootstrapExit
```

Esse passo baixa torch CPU, sentence-transformers, MCP SDK, NumPy e sqliteai-vector do PyPI. Pode levar vários minutos.

Se a empresa exige espelho interno do PyPI, use o `PIP_INDEX_URL` já configurado pela TI. Não passe `--index-url`, `--extra-index-url` ou `--trusted-host` não aprovados.

Gate:
- `$BootstrapExit` igual a `0`.
- `Bootstrap local concluído.` impresso.
- Existe `$ProjectRoot\.venv\Scripts\python.exe`.

```powershell
& (Join-Path $ProjectRoot '.venv\Scripts\python.exe') -c "import sqlite_vector.binaries, sentence_transformers, mcp, numpy; print('imports ok')"
```

## Passo 4 — Instalar o atalho `ks`

```powershell
$KsSource = Join-Path (Split-Path $KitRoot -Parent) 'tools\ks.py'
if (-not (Test-Path $KsSource)) { $KsSource = Join-Path (Split-Path $KitRoot -Parent) 'bin\ks.py' }
$KsCmdSource = Join-Path (Split-Path $KsSource -Parent) 'ks.cmd'
$McpEntrySource = Join-Path (Split-Path $KsSource -Parent) 'mcp_entry.py'
Test-Path $KsSource
Test-Path $KsCmdSource
Test-Path $McpEntrySource
New-Item -ItemType Directory -Force (Join-Path $ProjectRoot 'bin') | Out-Null
Copy-Item $KsSource (Join-Path $ProjectRoot 'bin\ks.py') -Force
Copy-Item $KsCmdSource (Join-Path $ProjectRoot 'bin\ks.cmd') -Force
Copy-Item $McpEntrySource (Join-Path $ProjectRoot 'bin\mcp_entry.py') -Force
& (Join-Path $ProjectRoot 'bin\ks.cmd') path
```

Gate: imprime `%USERPROFILE%\knowledge` e termina com código 0.

## Passo 5 — Baixar o modelo e validar o runtime

```powershell
& (Join-Path $ProjectRoot 'bin\ks.cmd') warmup
& (Join-Path $ProjectRoot 'bin\ks.cmd') health
```

O primeiro comando baixa ~471 MB para `%USERPROFILE%\.cache\huggingface`. Aquece o modelo em ~90 s nesta classe de máquina.

Gate:
- `warmup` retorna `"ready": true` (ou `model_ready: true`).
- `health` retorna `"ok": true` e `"problems": []`.

Se a rede corporativa bloquear o HuggingFace, pare. Não desative verificação TLS, não use espelho não aprovado e não baixe modelo de fonte alternativa.

## Passo 6 — Instalar regras e skill do Antigravity

```powershell
& $PythonExe (Join-Path $KitRoot 'scripts\install_antigravity_rules.py') --project-root $ProjectRoot --dry-run
& $PythonExe (Join-Path $KitRoot 'scripts\install_antigravity_rules.py') --project-root $ProjectRoot
```

Isso cria ou mescla:

- `$ProjectRoot\AGENTS.md` com bloco `<!-- BEGIN KNOWLEDGE STACK ANTIGRAVITY -->`.
- `$ProjectRoot\.agents\skills\vector-memory\SKILL.md`.
- `$ProjectRoot\.agents\skills\graphify\SKILL.md` (versão corporativa, sem pipeline semântico).
- `$ProjectRoot\.agents\rules\graphify.md` (regra always_on para AST local).
- `$ProjectRoot\.agents\workflows\graphify.md` (workflow corporativo; substitui o upstream com backup).

Gate: os cinco caminhos existem. Se `AGENTS.md` já existia, o script imprimiu o caminho do backup.

Abra `%USERPROFILE%\knowledge` como workspace no Antigravity para que `AGENTS.md` e `.agents/skills` sejam descobertos.

## Passo 7 — Registrar o MCP no Antigravity

Decisão humana obrigatória antes deste passo:

- `global` — memória disponível em todos os workspaces da máquina. Recomendado para memória central da empresa.
- `workspace` — memória disponível somente quando o workspace for `%USERPROFILE%\knowledge`. Mais restrito.

Pergunte ao usuário e use o escopo escolhido. Nunca registre os dois.

```powershell
# Exemplo com global. Troque por workspace se a política da empresa exigir.
& $PythonExe (Join-Path $KitRoot 'scripts\install_antigravity_mcp.py') --project-root $ProjectRoot --scope global --dry-run
```

Revise o JSON impresso. Depois:

```powershell
& $PythonExe (Join-Path $KitRoot 'scripts\install_antigravity_mcp.py') --project-root $ProjectRoot --scope global
Get-Content $McpGlobal -Raw | ConvertFrom-Json | Out-Null
```

Gate:
- JSON válido.
- Entrada `mcpServers.project_memory` com `command` apontando para `$ProjectRoot\.venv\Scripts\python.exe`.
- `enabledTools` com exatamente as seis ferramentas `memory_*`.
- Backup impresso quando o arquivo já existia.

No Antigravity: **Customizations → Installed → MCP Servers**. Se o servidor não aparecer, use **View raw config** para confirmar o arquivo em uso e reinicie o servidor.

Gate final do MCP:
- Servidor `project_memory` conectado.
- Seis ferramentas listadas.
- Uma chamada `memory_stats` responde. A permissão MCP deve aparecer como **Ask**; aprove manualmente.

## Passo 8 — Primeiro índice e prova de busca

Coloque documentos curados em `$ProjectRoot\knowledge\{architecture,decisions,apis,runbooks}` antes deste passo. Não copie documentos internos para o chat.

```powershell
& (Join-Path $ProjectRoot 'bin\ks.cmd') index --dry-run
& (Join-Path $ProjectRoot 'bin\ks.cmd') index
& (Join-Path $ProjectRoot 'bin\ks.cmd') stats
```

Gate:
- `index` termina com código 0.
- `stats.documents` maior que zero, se houver documentos.
- `stats.missing_documents` igual a zero.

Prova de busca:

```powershell
& (Join-Path $ProjectRoot 'bin\ks.cmd') search "decisão de arquitetura" --top-k 2
```

Gate: retorna pelo menos um trecho com `source` dentro de `knowledge/`.

## Passo 9 — Permissões recomendadas

Mantenha o preset **Default** ou **Request Review**. Não use **Turbo**.

- MCP continua em **Ask** por padrão. Não adicione `mcp(*)` à lista Allow.
- Se quiser menos prompts, libere somente leitura: `mcp(project_memory/memory_search)` e `mcp(project_memory/memory_get)`.
- `memory_index` grava no banco: deixe em Ask.
- Não crie regra Allow para `command(*)`.

## Passo 10 — Automação opcional (Task Scheduler)

Só execute com aprovação explícita. Cria tarefas do usuário atual, sem administrador.

```powershell
$VenvPy = Join-Path $ProjectRoot '.venv\Scripts\python.exe'
$KsPy = Join-Path $ProjectRoot 'bin\ks.py'
$IndexCmd = '"' + $VenvPy + '" "' + $KsPy + '" index'
$BackupCmd = '"' + $VenvPy + '" "' + $KsPy + '" backup --keep 14'
$IndexCmd
$BackupCmd
```

Revise os dois comandos impressos. Depois:

```powershell
schtasks /Create /TN "KnowledgeStack\Index" /SC MINUTE /MO 5 /TR $IndexCmd /F
schtasks /Create /TN "KnowledgeStack\Backup" /SC DAILY /ST 03:10 /TR $BackupCmd /F
schtasks /Query /TN "KnowledgeStack\Index"
schtasks /Query /TN "KnowledgeStack\Backup"
```

Se `schtasks` retornar acesso negado, pare. Não tente elevar. Automação é opcional; o setup funciona sem ela.

## Passo 11 — Extras opcionais (só com aprovação explícita)

Estes dois componentes ficam fora do padrão de segurança porque instalam código de terceiros ou adicionam ferramentas que não são necessárias para a memória. Rode apenas se a empresa aprovar e se o usuário pedir.

### 11.1 Graphify (grafo de código, local)

Grafo estrutural por AST. Não usa LLM quando `--code-only` está presente. O wrapper `graphify-company.cmd` força `GRAPHIFY_BACKEND=none`, então uma execução acidental sem `--code-only` falha em vez de enviar o corpus para um provedor.

```powershell
uv --version
uv tool install "graphifyy==0.9.123"
graphify --version
$WrapDir = Split-Path $KitRoot -Parent
$Wrapper = Join-Path $WrapDir 'tools\graphify-company.cmd'
$Guard = Join-Path $WrapDir 'tools\graphify_company.py'
if (-not (Test-Path $Wrapper)) { $Wrapper = Join-Path $WrapDir 'bin\graphify-company.cmd' }
if (-not (Test-Path $Guard)) { $Guard = Join-Path $WrapDir 'bin\graphify_company.py' }
Copy-Item $Wrapper (Join-Path $ProjectRoot 'bin\graphify-company.cmd') -Force
Copy-Item $Guard (Join-Path $ProjectRoot 'bin\graphify_company.py') -Force
```

Se `uv` não existir, pare e peça instalação aprovada. Não use `pip install --user`.

Não execute `graphify install`. A skill e a regra seguras vêm do Passo 6. O wrapper bloqueia `install`, então o pipeline completo do upstream nunca é instalado.

No projeto:

```powershell
Push-Location $ProjectRoot
if (-not (Test-Path '.graphifyignore')) { Copy-Item (Join-Path $KitRoot 'templates\GRAPHIFYIGNORE.block') '.graphifyignore' }
& (Join-Path $ProjectRoot 'bin\graphify-company.cmd') . --no-viz --code-only
& (Join-Path $ProjectRoot 'bin\graphify-company.cmd') install
Pop-Location
```

Gate:
- `graphify-out\graph.json` existe.
- `& (Join-Path $ProjectRoot 'bin\graphify-company.cmd') query "onde fica a configuração?"` responde.
- O comando `install` termina com código `2` e mensagem de bloqueio.
- `graphify-out\` está no `.gitignore` e no `.graphifyignore`.

Nunca rode `graphify .` sem `--code-only` em repositório da empresa. Sem a flag, o CLI conta `README.md` e qualquer `.md`, `.pdf`, paper ou imagem como arquivo semântico e escolhe automaticamente um backend pelas chaves de ambiente: Gemini, Kimi, Claude, OpenAI, DeepSeek, Azure, Bedrock e Ollama. Bedrock também é selecionado por `AWS_REGION`, `AWS_DEFAULT_REGION` ou `AWS_PROFILE`, mesmo sem chave explícita. Com `GRAPHIFY_BACKEND=none`, a extração semântica é pulada com aviso e o grafo sai só com código; os documentos não entram.

Atenção: uma falha de extração semântica pode terminar com código de saída `0` e grafo parcial. Leia a saída; não confie só no exit code.

Atenção: o wrapper só protege a invocação que passa por ele. Não crie alias de `graphify` puro e não use o binário direto. Se a política exigir bloqueio técnico, aplique AppLocker/Política de Software Restriction ao `graphify.exe` e libere apenas `graphify-company.cmd`.

Também evite:
- `graphify add <url>` com URL interna ou autenticada.
- `--postgres`, `--google-workspace` e `--neo4j-push` sem necessidade aprovada.
- Abrir `graphify-out\graph.html` em máquina sem rede: o HTML referencia d3, vis e mermaid por CDN. Use `--no-viz`.

### 11.2 Caveman (somente skills de estilo)

Caveman não tem plugin para o Antigravity App/IDE. Este setup instala apenas três skills de estilo vendorizadas no kit (`caveman`, `ultracave`, `megacave`), copiadas de `v5.0.0` e verificadas por SHA-256. Não usa Node, não usa `npx`, não baixa código e não instala plugin, hooks, roteamento, `caveman-compress`, `caveman-stats` ou skills de nuvem.

```powershell
& $PythonExe (Join-Path $KitRoot 'scripts\install_antigravity_caveman.py') --project-root $ProjectRoot --dry-run
& $PythonExe (Join-Path $KitRoot 'scripts\install_antigravity_caveman.py') --project-root $ProjectRoot
Get-ChildItem (Join-Path $ProjectRoot '.agents\skills') -Name
```

Gate:
- Existem `caveman\SKILL.md`, `ultracave\SKILL.md` e `megacave\SKILL.md` em `.agents\skills`.
- O script não imprimiu erro de checksum.
- `Get-Command caveman -ErrorAction SilentlyContinue` não retorna binário. Se retornar, apenas avise; não execute `caveman enable`.

Ativação é manual, por skill, a cada sessão. Para voltar ao estilo normal, diga `stop caveman`. Sem plugin não há flag persistente.

Proibido neste componente:
- `caveman enable`, roteamento de provider, proxy, `caveman-mcp`, `cavemem`, `--with-mcp-shrink`.
- Gateway `gateway.caveman.so` e qualquer skill de nuvem.
- `caveman-compress` em qualquer arquivo da empresa. A skill envia conteúdo ao provedor de LLM e grava backup local.

Se a política da empresa proibir instruções de estilo adicionais, não instale Caveman. A memória vetorial e o Graphify funcionam sem ele.

## Passo 12 — Auditoria de segurança

Rode sem imprimir valores de variáveis.

```powershell
Get-ChildItem Env: | Where-Object Name -match 'API_KEY|AWS_|AZURE_|GEMINI|ANTHROPIC|OPENAI|DEEPSEEK|MOONSHOT' | Select-Object -ExpandProperty Name
Get-Command caveman -ErrorAction SilentlyContinue
Get-ChildItem (Join-Path $ProjectRoot '.agents\skills') -Name
& (Join-Path $ProjectRoot 'bin\graphify-company.cmd') install
$McpFile = if (Test-Path $McpGlobal) { $McpGlobal } else { $McpWorkspace }
(Get-Content $McpFile -Raw | ConvertFrom-Json).mcpServers.PSObject.Properties.Name
```

Gate:
- A lista de variáveis mostra só nomes. Nenhuma execução precisa dessas chaves; o MCP e o Graphify corporativo não as usam.
- `caveman` não aparece como binário. Se aparecer, não execute `caveman enable`.
- `.agents\skills` contém apenas as skills do stack; nenhuma skill de nuvem (`caveman-setup`, `caveman-learn`, `caveman-manage`, `caveman-optimize`, `caveman-evidence-review`, `caveman-discover`).
- Skills globais herdadas de instalações antigas: liste `%USERPROFILE%\.gemini\config\skills` e `%USERPROFILE%\.agents\skills`. Se existir `graphify` global, skill Caveman de nuvem, `caveman-compress` ou `caveman-stats`, mova para `.disabled` com aprovação. Skill de projeto tem precedência, mas a global ainda pode ser escolhida pelo agente.
- O comando `graphify-company ... install` termina com código `2` e mensagem de bloqueio.
- O `mcp_config.json` contém somente `project_memory`; inspecione `enabledTools` e confirme as seis ferramentas `memory_*`.

Teste do bloqueio de segredo na indexação:

```powershell
$Probe = Join-Path $ProjectRoot 'knowledge\probe-secret.md'
Set-Content -Path $Probe -Value 'TOKEN=AKIAABCDEFGHIJKLMNOP' -Encoding utf8
& (Join-Path $ProjectRoot 'bin\ks.cmd') index --dry-run
Remove-Item $Probe -Force
```

Gate: `ignored_files` maior ou igual a `1` e a lista `ignored` mostra `possível segredo no conteúdo`.

Se o projeto for repositório Git:

```powershell
Push-Location $ProjectRoot
git check-ignore -v graphify-out\graph.json
git check-ignore -v .local\vector-memory.db
Pop-Location
```

Gate: os dois comandos imprimem a regra de ignore. Se falharem, corrija `.gitignore` antes do relatório.

## Passo 13 — Relatório de auditoria

Crie `$ProjectRoot\SETUP-ANTIGRAVITY-RESULT.md` com:

- data e hora local;
- versão do Windows e arquitetura;
- caminho e versão do Python (`$PythonExe`);
- caminho do kit e commit/tag, se for repositório Git;
- caminho do projeto e do venv;
- resultado de `ks health` sem dados sensíveis (apenas `ok`, `problems`, contagens);
- escopo MCP escolhido (`global` ou `workspace`) e caminho do arquivo;
- caminho do backup do `mcp_config.json`, se houve;
- Quantidade de ferramentas MCP conectadas.
- Tarefas agendadas criadas, se houver.
- Extras instalados, se houver: Graphify (versão, wrapper, bloqueio de `install`) e Caveman (três skills vendorizadas, checksums).
- Resultado da auditoria de segurança: chaves no ambiente (só nomes), ausência de binário `caveman`, skills instaladas, arquivos ignorados, MCP com seis ferramentas.
- Lista do que não foi instalado: roteamento Caveman, gateway, proxy, MCP remoto, serviço Windows.

Não inclua conteúdo de documentos, tokens, caminhos de rede interna nem credenciais.

## Rollback

```powershell
# Remove a entrada MCP (com backup)
& $PythonExe (Join-Path $KitRoot 'scripts\install_antigravity_mcp.py') --project-root $ProjectRoot --scope global --remove

# Remove apenas arquivos que o setup criou
Remove-Item (Join-Path $ProjectRoot '.agents\skills\vector-memory') -Recurse -Force -ErrorAction SilentlyContinue
```

Para `AGENTS.md`, restaure o backup impresso no Passo 6. Para apagar o projeto inteiro, peça confirmação humana explícita; `Remove-Item $ProjectRoot -Recurse` é irreversível.

## O que não fazer

- Não ative roteamento Caveman, proxy, `caveman-mcp`, `cavemem` ou `gateway.caveman.so`.
- Não use skills de nuvem, mesmo que apareçam instaladas em `%USERPROFILE%\.agents\skills`.
- Não rode `graphify .` sem `--code-only` em repositório da empresa.
- Não coloque `knowledge/` em repositório público, chat, issue ou e-mail.
- Não rode `pip install` fora do venv, nem com `--trusted-host`.
- Não altere modelo, dimensão, chunking ou schema sem backup e aprovação.
