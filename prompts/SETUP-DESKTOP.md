# Knowledge Stack — instalação e replicação

Runbook canônico. Substitui o `SETUP.md` do kit original, que continua em `kit/SETUP.md` como referência histórica.

Windows com Google Antigravity: use `prompts/SETUP-WINDOWS-ANTIGRAVITY.md`. Este runbook cobre Linux/macOS com OpenCode.

---

## 0. O que é e onde fica

Stack local de recuperação de conhecimento para o OpenCode: memória semântica documental (SQLite + SQLite-Vector + FTS5, embeddings multilíngues em CPU), grafo estrutural de código (Graphify) e compressão de linguagem (Caveman). Nada de serviço remoto no caminho de indexação ou busca.

| Componente | Papel | Caminho |
|---|---|---|
| Raiz do projeto | payload, venv, banco, docs | `~/knowledge` |
| Runtime | indexação, busca, MCP | `~/knowledge/.opencode/knowledge-stack/` |
| venv | dependências isoladas | `~/knowledge/.venv/` |
| Banco | documentos, chunks, vetores, FTS5 | `~/knowledge/.local/vector-memory.db` |
| Documentos curados | `.md/.mdx/.txt/.rst` | `~/knowledge/knowledge/{architecture,decisions,apis,runbooks}/` |
| Config da memória | modelo, dimensão, chunk | `~/knowledge/.env.knowledge-stack` |
| MCP | `project_memory`, global | `~/.config/opencode/opencode.json` |
| Agentes/skills/comandos | especialistas do stack | `~/.config/opencode/{agents,skills,commands}/` |
| Regras always-on | blocos delimitados | `~/.config/opencode/AGENTS.md` + `~/knowledge/AGENTS.md` |
| Atalho | `ks index/search/stats/verify/backup/repair` | `~/knowledge/bin/ks` → `~/.local/bin/ks` |
| Kit, bundle, backups | fonte e arquivo | `~/.local/share/knowledge-stack/` |
| Graphify | grafo por projeto | `graphify-out/` no projeto |
| Caveman | plugin, comandos, skills | `~/.config/opencode/plugins/caveman/` + `~/.config/caveman/config.json` |

Versões validadas em 29/11/2026:

```
Linux 7.2.15 x86_64 (Omarchy/Arch)   Python 3.14.8
Node 26.13.1   npm 11.20.0   uv 0.13.10   git 2.56.0   OpenCode 2.4.2
torch 2.15.0+cpu   sentence-transformers 5.7.0   sqliteai-vector 1.2.0 (AVX2)
mcp 1.30.0   graphify 0.9.123   caveman v5.0.0   modelo intfloat/multilingual-e5-small (384d)
```

---

## 1. Pré-requisitos

- Python 3.10+ (testado em 3.14.8)
- Node 22.13+ para o CLI do Caveman; o plugin funciona com Node 18+
- `git`, `unzip`/`tar`, `uv` (recomendado), OpenCode
- Disco: ~2,1 GB (venv 1,5 GB + modelo 471 MB)
- RAM: ~1 GB livre durante a busca

Arch/Omarchy:

```bash
sudo pacman -S --needed python nodejs npm git tar unzip
uv --version
```

Windows: use `py`/`python`, venv em `.venv\Scripts\`, config global em `%APPDATA%\opencode\`. Ajuste todos os caminhos.

---

## 2. Instalação a partir do bundle (recomendado)

O bundle já contém o kit com as correções e melhorias aplicadas, o `ks`, este runbook e três documentos iniciais.

### 2.1 Copiar e verificar

Copie `knowledge-stack-bundle-<data>.tar.gz` para a máquina nova e confira o hash publicado junto (`knowledge-stack-bundle-<data>.tar.gz.sha256`):

```bash
sha256sum -c knowledge-stack-bundle-20261129.tar.gz.sha256
```

Se não bater, pare.

### 2.2 Extrair

```bash
mkdir -p ~/.local/share
tar -xzf knowledge-stack-bundle-20261129.tar.gz -C ~/.local/share
ls ~/.local/share/knowledge-stack   # kit  bin  seed  SETUP-DESKTOP.md
```

### 2.3 Criar a raiz e instalar o payload

```bash
mkdir -p ~/knowledge
python3 ~/.local/share/knowledge-stack/kit/scripts/install_project_payload.py --target ~/knowledge --dry-run
python3 ~/.local/share/knowledge-stack/kit/scripts/install_project_payload.py --target ~/knowledge
```

Cria `.opencode/knowledge-stack/`, as quatro pastas de `knowledge/`, `.env.knowledge-stack.example` e mescla blocos de ignore em `.gitignore` e `.graphifyignore`. Nunca altera `.env`. Nunca aponte `--target` para a pasta do kit.

### 2.4 venv com torch CPU-only — a ordem importa

Se rodar o bootstrap antes, o pip baixa wheels CUDA: 5,8 GB de venv em vez de 1,5 GB, sem uso de GPU.

```bash
cd ~/knowledge
python3 -m venv .venv
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu
python3 .opencode/knowledge-stack/scripts/bootstrap_local.py
.venv/bin/python -c "import torch; print(torch.__version__, torch.version.cuda)"   # 2.15.0+cpu None
```

### 2.5 Atalho `ks`

```bash
install -m 0755 ~/.local/share/knowledge-stack/bin/ks ~/knowledge/bin/ks 2>/dev/null || {
  mkdir -p ~/knowledge/bin
  install -m 0755 ~/.local/share/knowledge-stack/bin/ks ~/knowledge/bin/ks
}
mkdir -p ~/.local/bin
ln -sfn ~/knowledge/bin/ks ~/.local/bin/ks
ks help
```

### 2.6 Documentos iniciais (opcional)

```bash
rsync -a ~/.local/share/knowledge-stack/seed/knowledge/ ~/knowledge/knowledge/
```

Contém arquitetura da stack, ADR da base central e o runbook de operação. Servem como exemplo de formato e já são conteúdo útil.

### 2.7 MCP global

Mescle **apenas** esta propriedade em `~/.config/opencode/opencode.json`, preservando o resto:

```json
{
  "mcp": {
    "servers": {
      "project_memory": {
        "type": "local",
        "command": ["./.venv/bin/python", "-m", "vector_memory.mcp_server"],
        "cwd": "~/knowledge",
        "environment": { "PYTHONPATH": ".opencode/knowledge-stack" },
        "timeout": { "startup": 180000, "catalog": 30000, "execution": 180000 }
      }
    }
  }
}
```

- `cwd` é a única âncora: `command` e `PYTHONPATH` são relativos a ele.
- O OpenCode expande `~` no `cwd`; não use `$HOME` em `command`, que não é expandido.
- Não adicione `enabled: true`; só `disabled: true` desliga.
- Não registre o mesmo nome em global e projeto.

### 2.8 Graphify

```bash
uv tool install graphifyy
graphify --version
graphify install --platform opencode
```

Grafo é por projeto, nunca na pasta de downloads:

```bash
cd ~/algum-projeto
graphify . --no-viz --code-only
graphify query "onde a autenticação é validada?"
```

`--code-only` usa AST local e não precisa de chave de API. Sem ele, projetos com docs ou imagens disparam extração semântica por LLM: o conteúdo é enviado ao provedor configurado e, sem chave, o comando falha com `no LLM API key found`.

Custo observado: 42 arquivos Java → 926 ms na primeira execução, 638 ms com cache, grafo de 1,6 MB e 339 nós. Projeto pequeno de 4 arquivos → ~520 ms, 96 KB.

Atualizar o grafo é rodar o mesmo comando de novo. Se `graphify-out/graph.json` estiver mais antigo que o último commit, o grafo está defasado.

### 2.9 Caveman

```bash
git clone --depth 1 --branch v5.0.0 https://github.com/JuliusBrussee/caveman.git \
  ~/.local/share/knowledge-stack/caveman-v5
cd ~/.local/share/knowledge-stack/caveman-v5
node installer/install.js --dry-run --only opencode
node installer/install.js --only opencode
mkdir -p ~/.config/caveman
printf '{\n  "defaultMode": "caveman"\n}\n' > ~/.config/caveman/config.json
```

**Não execute `caveman enable opencode`**: altera roteamento e pode mexer em provider/endpoint/modelo. CLI opcional para `caveman doctor`: `npm i -g @caveman-ai/cli`.

Ao rodar `caveman doctor`, é esperado ver `caveman-proxy, caveman-engine, caveman-mcp, cavemem not installed` e `routing: not set up`. Isso se refere ao runtime de proxy/roteamento, que o setup deixa desligado de propósito. O estilo (regras, comandos, skills, `defaultMode`) está ativo e não depende desses binários.

### 2.10 Agentes, skills e regras

```bash
cd ~/knowledge
python3 ~/.local/share/knowledge-stack/kit/scripts/install_opencode_rules.py --dry-run
python3 ~/.local/share/knowledge-stack/kit/scripts/install_opencode_rules.py
```

Instala 5 agentes, 4 skills e 3 comandos globais e mescla os blocos delimitados por marcadores nos dois `AGENTS.md`. Conteúdo fora dos marcadores é preservado.

### 2.10.1 Documentar conhecimento

`/documentar` transforma a sessão em documento: identifica candidato, verifica duplicata com `ks search`, propõe caminho e resumo, espera aprovação, escreve, indexa e valida. A regra always-on em `AGENTS.md` faz o agente oferecer isso quando aparece decisão, causa não óbvia de bug, procedimento repetível ou contrato de API — no máximo uma oferta por assunto, nunca no meio da tarefa.

### 2.11 Indexar e validar

```bash
cd ~/knowledge && ks index && ks verify && ks stats
```

---

## 3. Instalação a partir do ZIP original do kit

Funciona, mas você perde as melhorias de chunking e de fusão. Aplicar no `kit/vector_memory/` extraído:

**Correção 1 — import ausente (sem ela `stats` e o MCP quebram):**

```bash
cd ~/.local/share/knowledge-stack/kit
grep -q '^from pathlib import Path' vector_memory/search.py \
  || sed -i '0,/^import re$/s//import re\nfrom pathlib import Path/' vector_memory/search.py
```

**Correção 2 — `fts_ready` sem commit (sem ela o FTS5 reconstrói em toda conexão):**

```bash
python3 - <<'PY'
from pathlib import Path
p = Path("vector_memory/db.py")
s = p.read_text()
old = """            "INSERT INTO memory_metadata(key, value) VALUES ('fts_ready', 'true')"
        )"""
new = """            "INSERT INTO memory_metadata(key, value) VALUES ('fts_ready', 'true')"
        )
        # Sem commit explícito o marcador se perde no close() e o rebuild roda em toda conexão.
        conn.commit()"""
if "Sem commit explícito" not in s:
    assert old in s, "trecho esperado não encontrado"
    p.write_text(s.replace(old, new, 1))
print("ok")
PY
```

Depois siga do passo 2.3 em diante. Para recuperar chunking estrutural, fusão por score, `ks repair` e `verify` completo, copie do bundle os arquivos `kit/vector_memory/{chunking,search,indexer,cli,embeddings,db}.py` e `kit/scripts/verify_environment.py`.

---

## 4. Validação

```bash
cd ~/knowledge
python3 -m compileall -q .opencode/knowledge-stack/vector_memory .opencode/knowledge-stack/scripts
ks verify
ks stats
ks search "como faço backup do banco?" --top-k 3
```

Esperado: `Integridade SQLite: ok`, `Integridade FTS5: ok`, `fts_ready: true`, `vector_backend: AVX2` (ou NEON), `search_mode: exact`, e um resultado com `score` acima de 0,7 apontando para o runbook.

Teste de schema:

```bash
cd ~/.local/share/knowledge-stack/kit
~/knowledge/.venv/bin/python -m pip install -q pytest
~/knowledge/.venv/bin/python -m pytest -q tests/test_schema.py
~/knowledge/.venv/bin/python -m pip uninstall -y -q pytest
```

Teste ponta a ponta isolado (não toca no banco real):

```bash
rm -rf /tmp/ks-e2e && mkdir -p /tmp/ks-e2e/knowledge/decisions && cd /tmp/ks-e2e
printf 'VECTOR_MEMORY_DB=/tmp/ks-e2e/db/mem.db\nVECTOR_MEMORY_ROOT=knowledge\n' > .env.knowledge-stack
printf '# Escolha de banco\n\nDecidimos usar SQLite com WAL porque o deploy e single-node.\n' \
  > knowledge/decisions/adr-001.md
export PYTHONPATH="$HOME/knowledge/.opencode/knowledge-stack"
"$HOME/knowledge/.venv/bin/python" -m vector_memory.cli index .
"$HOME/knowledge/.venv/bin/python" -m vector_memory.cli search "por que nao usamos Postgres?" --top-k 3
```

Passa se `indexed_documents: 1` e a busca devolve `decisions/adr-001.md`. O primeiro comando baixa o modelo (471 MB).

MCP:

```bash
grep "mcp connected" ~/.local/share/opencode/log/opencode.log | tail -2
# esperado: message="mcp connected" server=project_memory tools=3
```

`opencode mcp list` pode imprimir `No MCP servers configured` mesmo com o servidor ativo: falso negativo do build 2.4.2. Não use como prova.

---

## 5. Operação diária

```bash
ks index                          # incremental por hash; pula inalterado em ~3 ms
ks search "pergunta" --top-k 3    # 1..8; padrão já é 3
ks stats
ks verify
ks backup
ks repair                         # reconstrói FTS5 se integrity-check falhar
ks optimize [--vacuum]            # compacta FTS5; roda junto do backup diário
ks log --last 10                  # últimas buscas: query, fontes, score, latência
ks log --stats                    # p50/p95, média de resultados, fontes mais usadas
ks index --prune                  # só ao sincronizar knowledge/ inteira
```

- Só `.md`, `.mdx`, `.txt`, `.rst` dentro de `knowledge/`, até 2 MB.

Configuração em `.env.knowledge-stack`:

| Variável | Padrão | Efeito |
|---|---|---|
| `VECTOR_MEMORY_DEFAULT_TOP_K` | 2 | trechos por busca |
| `VECTOR_MEMORY_MIN_SCORE` | 0.62 | descarta trecho abaixo do score; 0 desliga |
| `VECTOR_MEMORY_MAX_RESULT_CHARS` | 1200 | teto de caracteres por trecho |
| `VECTOR_MEMORY_MAX_RESULT_TOKENS` | 1200 | orçamento total de tokens por busca (trechos inteiros) |
| `VECTOR_MEMORY_LOG` | 1 | log de recuperação em `.local/retrieval-log.jsonl` |
| `VECTOR_MEMORY_PER_SOURCE` | 2 | trechos por documento |
| `VECTOR_MEMORY_PER_SOURCE_ADAPTIVE` | 1 | sobe para 3 quando há 1–2 fontes |
| `VECTOR_MEMORY_WARMUP` | 1 | aquece o modelo em background no MCP |
| `VECTOR_MEMORY_LEXICAL_FALLBACK` | 1 | `mode=auto` usa FTS5 durante o warmup |
| `VECTOR_MEMORY_CHUNK_TOKENS` | 350 | tamanho do chunk |
| `VECTOR_MEMORY_OVERLAP_TOKENS` | 50 | sobreposição entre chunks |
| `VECTOR_MEMORY_APPROXIMATE_SEARCH` | 0 | busca quantizada (off até medir recall) |
- `--prune` nunca automático.
- Backup em `~/knowledge/.local/backups/vector-memory-<timestamp>.db`. Nunca copie o `.db` aberto (WAL).
- Reindexar do zero ao mudar modelo, dimensão ou chunking:

```bash
cd ~/knowledge
rm -f .local/vector-memory.db .local/vector-memory.db-wal .local/vector-memory.db-shm
ks index && ks verify
```

### Automação com systemd (opcional, recomendada)

Sem automação, indexar e fazer backup dependem de você. Com estes quatro arquivos, a indexação roda a cada 5 minutos e o backup, diariamente.

`~/.config/systemd/user/ks-index.service`:

```ini
[Unit]
Description=Indexa knowledge/ na memoria vetorial local

[Service]
Type=oneshot
WorkingDirectory=%h/knowledge
ExecStart=%h/knowledge/bin/ks index
Nice=10
IOSchedulingClass=idle
```

`~/.config/systemd/user/ks-index.timer`:

```ini
[Unit]
Description=Indexacao incremental periodica de knowledge/

[Timer]
OnBootSec=2min
OnUnitActiveSec=5min
Persistent=true

[Install]
WantedBy=timers.target
```

`~/.config/systemd/user/ks-backup.service`:

```ini
[Unit]
Description=Backup integro do banco da memoria vetorial local

[Service]
Type=oneshot
WorkingDirectory=%h/knowledge
ExecStart=%h/knowledge/bin/ks backup --keep 14
Nice=10
IOSchedulingClass=idle
```

`~/.config/systemd/user/ks-backup.timer`:

```ini
[Unit]
Description=Backup diario da memoria vetorial

[Timer]
OnCalendar=daily
RandomizedDelaySec=15min
Persistent=true

[Install]
WantedBy=timers.target
```

Ativar e testar:

```bash
systemctl --user daemon-reload
systemctl --user enable --now ks-index.timer ks-backup.timer
systemctl --user list-timers 'ks-*' --no-pager
systemctl --user start ks-index.service ks-backup.service
journalctl --user -u ks-index.service -n 20 --no-pager
```

- Indexação sem mudanças custa ~3 ms de SQLite (o processo Python sobe em ~0,5 s). Não carrega o modelo quando nada mudou.
- `--keep 14` mantém os 14 backups mais recentes; os antigos são removidos após o novo passar no `integrity_check`.
- Unidades de usuário rodam com a sessão. Para rodar sem login ativo: `loginctl enable-linger $USER`.
- Não use `--prune` no timer. Prune continua manual e explícito.

### Atualizar o código do runtime

O servidor MCP carrega o módulo em memória e não recarrega sozinho. Se você atualizar `.opencode/knowledge-stack/` com o OpenCode aberto, o servidor antigo continua atendendo e pode reindexar com o chunking velho, gravando `chunking_version` desatualizada no banco.

Ordem correta:

1. Feche o OpenCode (ou encerre os processos `vector_memory.mcp_server`).
2. Atualize os arquivos do runtime.
3. `ks index` pela CLI.
4. `ks verify` e confira `chunking_version` em `memory_documents`.
5. Abra o OpenCode de novo.

Conferir a versão gravada:

```bash
.venv/bin/python -c "
import sqlite3; c=sqlite3.connect('.local/vector-memory.db')
print(c.execute('SELECT DISTINCT chunking_version FROM memory_documents').fetchall())"
```

---

## 6. Baseline medido

| Métrica | Valor |
|---|---|
| Busca a frio (carrega modelo) | ~93 s neste host; em background no MCP |
| Busca quente, corpus pequeno | 22–28 ms |
| `stats` | 2 ms |
| Index sem mudanças | 3–7 ms |
| Payload por busca | ~482 tokens com `k=2` (orçamento 1200) |
| Startup MCP + initialize | 466 ms |
| RSS pico | 958 MB |
| venv CPU-only | 1,5 GB |
| Modelo E5 | 471 MB |
| Schema das 3 tools MCP | 1424 chars (~356 tokens) |
| Contexto fixo (dois `AGENTS.md`) | 7727 chars (~1,9k tokens) |
| Payload de busca, `top_k=2` / `3` / `4` | 2.143 / 2.936 / 3.844 chars |

Escala da busca exata (mediana, 5 execuções):

| Chunks | Vetor | FTS5 (pior caso) |
|---|---|---|
| 1.000 | 0,6 ms | 1,3 ms |
| 5.000 | 3,0 ms | 5,9 ms |
| 20.000 | 12,6 ms | 24,2 ms |
| 50.000 | 31,0 ms | 60,8 ms |

Busca quente fica na casa de dezenas de ms neste corpus. O gargalo é o warmup do PyTorch. Acima de 50 mil chunks, avalie `build_quantization.py --qbits 4` e compare recall antes de ligar `VECTOR_MEMORY_APPROXIMATE_SEARCH=1`.

Qualidade: pergunta relevante pontua 0,73–0,83; pergunta fora do corpus fica perto de 0,57.

---

## 7. Troubleshooting

| Sintoma | Causa | Correção |
|---|---|---|
| `NameError: name 'Path' is not defined` | kit sem a correção 1 | aplicar, reinstalar payload, reiniciar sessão |
| `memory_stats` falha mas CLI funciona | servidor MCP antigo em memória | reiniciar OpenCode |
| Index usa chunking/embeddings antigos após atualizar o código | servidor MCP em execução mantém o módulo em memória | reiniciar OpenCode antes de reindexar |
| FTS reconstrói a cada busca | kit sem a correção 2 | aplicar e `ks repair` |
| Busca retorna `[]` | `knowledge/` vazio ou não indexado | `ks index`; `ks stats` |
| Resultado irrelevante | corpus pequeno, termo não documentado | escrever doc; `score` < 0,65 é sinal fraco |
| Primeira busca ~90 s | carrega o modelo | normal no CLI; o MCP aquece em background e usa FTS5 enquanto isso |
| `ks search` sempre ~90 s | cada execução da CLI é um processo novo e `--mode semantic` espera o modelo | use `mode=auto`/MCP para busca quente |
| `Warning: You are sending unauthenticated requests to the HF Hub` | sem `HF_TOKEN` | cosmético |
| `caveman doctor` não existe | CLI não instalado | `npm i -g @caveman-ai/cli` |
| venv com 5,8 GB | torch CUDA | recriar venv na ordem do passo 2.4 |
| MCP não aparece no `mcp list` | falso negativo do 2.4.2 | conferir log `mcp connected` |

---

## 8. O que não fazer

1. `caveman enable opencode` sem querer roteamento alterado.
2. Indexar repositório inteiro ou pasta de downloads.
3. Copiar `.db` aberto em vez de `ks backup`.
4. Mover `~/knowledge` sem atualizar `command`, `cwd` e `PYTHONPATH` do MCP.
5. Trocar modelo, dimensão ou chunking sem reindexar do zero.
6. Rodar `graphify .` em pasta com gigabytes de PDFs e ISOs.
7. Instalar dois servidores MCP com o mesmo nome.
8. Declarar sucesso sem o teste ponta a ponta do passo 4.

---

## 9. Checklist

- [ ] Bundle copiado e hash conferido
- [ ] Extraído em `~/.local/share/knowledge-stack/`
- [ ] Payload instalado em `~/knowledge` (dry-run antes)
- [ ] venv criado com torch CPU-only (`torch.version.cuda is None`)
- [ ] `bootstrap_local.py` concluído com os 5 imports OK
- [ ] `ks` instalado e no `PATH`
- [ ] MCP global com caminhos absolutos; log `mcp connected tools=3`
- [ ] Graphify instalado e integrado; grafo por projeto
- [ ] Caveman v5.0.0, `defaultMode: caveman`, sem `enable`
- [ ] Agentes, skills e comandos globais instalados
- [ ] `compileall`, `verify`, `stats`, `pytest` e E2E passando
- [ ] `knowledge/` com documentos aprovados e indexados
- [ ] `ks backup` executado
