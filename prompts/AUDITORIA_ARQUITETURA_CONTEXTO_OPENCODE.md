# Auditoria técnica do stack de conhecimento, memória e economia de contexto do OpenCode

> **Instrução para o OpenCode:** leia este documento e execute uma auditoria crítica do ambiente e do repositório disponíveis nesta sessão. Seu objetivo é verificar quais propostas fazem sentido na implementação real, identificar lacunas e recomendar uma arquitetura melhor para desempenho, sustentabilidade operacional e redução de tokens. **Este documento é uma hipótese de arquitetura, não uma especificação que deve ser aceita automaticamente.**

## 0. Regras obrigatórias da auditoria

1. **Comece em modo somente leitura.** Não edite, crie, apague, mova, instale ou atualize arquivos, dependências, extensões, configurações, hooks, plugins, servidores MCP ou bancos de dados.
2. Não execute comandos de instalação, migração, limpeza, compactação, reindexação, exclusão, `prune`, `vacuum`, `reset`, `uninstall` ou qualquer comando com efeitos colaterais.
3. Não faça chamadas a serviços externos, provedores de IA ou APIs pagas. Não baixe modelos ou dependências. A consulta à documentação pública só deve ocorrer se a ferramenta de navegação já estiver disponível e a consulta for necessária para validar uma versão ou comportamento atual.
4. Não exiba valores de `.env`, tokens, chaves, credenciais, conteúdo privado de bancos ou dados pessoais. É suficiente informar que um segredo foi encontrado, indicando somente o nome da variável/arquivo e o risco. Não copie seu valor para o relatório.
5. Não presuma que o kit, os caminhos, os agentes, as skills ou as integrações descritas abaixo estão instalados. Descubra o que realmente existe no ambiente. Diferencie claramente **encontrado**, **não encontrado**, **não verificável** e **proposto**.
6. Não trate documentação, nome de pacote, README ou configuração como prova de funcionamento. Procure evidências executáveis e, quando seguro, faça apenas verificações não destrutivas.
7. Não altere o comportamento do OpenCode nem tente otimizar a configuração durante esta auditoria. Primeiro entregue o diagnóstico e o plano priorizado. Qualquer implementação deverá ser uma etapa separada, após aprovação explícita.
8. Se não houver acesso a algum caminho, ferramenta, log ou métrica, declare a limitação. Não invente resultados, percentuais de economia, benchmarks ou estado de instalação.
9. Ao citar uma conclusão, informe a evidência: caminho do arquivo, seção/configuração, comando somente de leitura utilizado, saída resumida ou URL oficial consultada. Não exponha segredos.
10. Não confunda redução de tokens enviados ao modelo com redução de custo financeiro. Registre separadamente tokens de entrada, tokens de entrada em cache, tokens de saída, chamadas, latência e custo estimado quando esses dados estiverem disponíveis.

## 1. Objetivo e contexto da arquitetura que deve ser avaliada

A intenção é construir um sistema local, persistente e reutilizável de conhecimento para o OpenCode, que evite enviar todo o histórico, documentação e código ao modelo em cada solicitação.

A arquitetura discutida até aqui contém ou considera os seguintes elementos — **todos precisam ser verificados no ambiente**:

- OpenCode como orquestrador principal.
- Instruções globais e por projeto via `AGENTS.md`.
- Agentes especialistas para arquitetura, Graphify, Caveman, memória vetorial e setup.
- Skills especializadas carregadas sob demanda, em vez de inserir seus textos completos em todas as chamadas.
- Banco local em arquivo SQLite, sem exigir um servidor PostgreSQL.
- Busca textual com SQLite FTS5.
- Busca semântica com extensão vetorial SQLite, anteriormente descrita como SQLite-Vector/`sqlite-vec` — identificar a extensão real e sua versão, sem assumir que nomes diferentes são equivalentes.
- Embeddings locais, tendo sido sugerido `intfloat/multilingual-e5-small` com 384 dimensões. Verificar modelo efetivo, licença, checksum, implementação, dimensões, normalização, limites e prefixos usados.
- Servidor MCP local para expor operações de memória ao OpenCode.
- Graphify para relações estruturais do código, como chamadas, dependências, símbolos, módulos e impacto de mudanças.
- Caveman como opção para reduzir verbosidade e/ou comprimir conteúdo, mas com componentes e efeitos distintos: skill de resposta, hooks/plugins, engine/proxy e MCP. A adoção completa não deve ser presumida nem recomendada sem auditoria individual.
- Scripts de setup idempotentes, backup e preservação de arquivos existentes.
- Possível evolução para memória em camadas, recuperação híbrida, orçamento de tokens, consolidação, deduplicação, cache de embeddings, métricas e política de retenção.

### Princípio arquitetural a validar

**O banco deve funcionar como memória externa pesquisável, não como um segundo prompt gigante.** O agente deve receber poucas instruções estáveis; identificar a necessidade da tarefa; consultar somente fontes relevantes; limitar e deduplicar os resultados; e anexar ao contexto apenas o conteúdo necessário, com origem e confiança. O histórico integral deve permanecer fora do contexto e ser recuperável sob demanda.

## 2. Inventário real do ambiente

Inspecione, quando acessíveis, sem modificar:

- Configurações do OpenCode em escopo global e do projeto, incluindo `opencode.json`, `opencode.jsonc` e diretórios de configuração pertinentes ao sistema operacional.
- `AGENTS.md`, `CLAUDE.md` e demais arquivos de instrução efetivamente carregados.
- `.opencode/agents/`, diretórios de skills e comandos, incluindo skills globais e de projeto.
- Configurações MCP, nomes dos servidores, comandos, argumentos, timeouts e permissões. Não mostre variáveis secretas.
- Arquivos do kit anteriormente proposto, se estiverem no workspace: `README.md`, `SETUP.md`, `schema.sql`, scripts, agentes, skills, comandos e documentação.
- Banco SQLite real, se localizado: tabelas, índices, triggers, FTS5, tabelas virtuais vetoriais, tamanho, pragmas relevantes, versão e integridade em modo estritamente não destrutivo.
- Código do servidor MCP e scripts que escrevem/leem o banco.
- Dependências e lockfiles, versões instaladas, licença e origem dos pacotes.
- Instalações e configurações reais de Graphify e Caveman.
- Logs e dados de uso disponíveis, respeitando privacidade.
- Git status e arquivos modificados antes da auditoria, apenas para registrar o estado inicial.

Não faça uma varredura irrestrita de todo o diretório pessoal. Restrinja-se ao workspace atual e aos caminhos de configuração necessários. Se for necessário inspecionar um caminho fora do workspace, justifique-o no relatório.

### Tabela de inventário obrigatória

| Componente | Esperado/proposto | Encontrado? | Versão/estado | Evidência | Risco ou lacuna |
|---|---|---|---|---|---|
| OpenCode/config | Configuração válida e enxuta | | | | |
| Instruções globais/projeto | `AGENTS.md` | | | | |
| Agentes | Especialistas | | | | |
| Skills | Carregamento sob demanda | | | | |
| SQLite | Banco local | | | | |
| FTS5 | Índice lexical | | | | |
| Extensão vetorial | Busca semântica | | | | |
| Modelo de embeddings | Local e validado | | | | |
| MCP de memória | Acesso controlado | | | | |
| Graphify | Grafo estrutural | | | | |
| Caveman | Componentes individuais | | | | |
| Cache de embeddings | Reuso por hash/modelo | | | | |
| Logs/métricas | Observabilidade | | | | |
| Backup/retention | Ciclo de vida dos dados | | | | |

## 3. Auditar o caminho completo de uma solicitação

Reconstrua o fluxo que realmente ocorre hoje, desde a entrada do usuário até a resposta. Não suponha que a arquitetura proposta já esteja conectada.

Avalie estas etapas e informe se existem, em que ordem e com quais custos:

1. **Montagem inicial do contexto:** system prompt, instruções globais, instruções do projeto, agentes, descrições de ferramentas, MCPs, skills disponíveis e contexto da sessão.
2. **Roteamento da intenção:** como se decide se a solicitação precisa consultar memórias, Graphify, arquivos, banco ou nenhuma fonte externa.
3. **Recuperação:** filtros SQL, FTS5, busca vetorial, Graphify e outras fontes utilizadas.
4. **Classificação dos resultados:** ranking, reranking, recência, importância, confiança, escopo do projeto e permissões.
5. **Expansão:** busca de registros relacionados, vizinhos do grafo, arquivos referenciados e histórico adicional.
6. **Preparação do contexto:** deduplicação, resumo, ordenação, atribuição de fonte e limite de tokens.
7. **Execução:** agente principal, subagentes, chamadas de ferramentas, MCPs e comandos.
8. **Resposta:** validação, citação das fontes e apresentação do resultado.
9. **Persistência:** quais fatos, decisões, soluções e eventos são gravados; quando e por quem.
10. **Manutenção:** consolidação, atualização, expiração, arquivamento, remoção, backup e reindexação.

Para cada etapa, identifique: dados de entrada, dados de saída, chamadas de modelo, chamadas de ferramenta, tokens adicionados, latência, possibilidade de falha, custo operacional e duplicação com outras etapas.

### Perguntas críticas

- O sistema consulta memória em solicitações triviais, mesmo quando não é necessário?
- A mesma memória pode ser recuperada por mais de uma ferramenta e injetada duas vezes?
- O agente lê arquivos inteiros quando bastaria ler símbolos, trechos ou resumos?
- O MCP devolve resultados extensos, JSON redundante, metadados inúteis ou conteúdo sem limite?
- As descrições de ferramentas e os prompts de agentes são grandes ou duplicados?
- Há instruções globais que deveriam ser específicas do projeto ou de uma skill?
- O roteamento para subagentes está sendo usado sem benefício claro?
- As consultas ao grafo expandem demais o contexto ou repetem o que a busca textual/vetorial já encontrou?
- A memória salva saídas de ferramentas enormes, código integral, logs completos ou informações transitórias sem valor futuro?
- A compactação de sessão está sendo usada como correção para um prompt inicial excessivamente grande?

## 4. Otimização de contexto e tokens

### 4.1 Separar instruções permanentes de conhecimento consultável

Verifique se `AGENTS.md` contém apenas regras realmente globais e curtas. Instruções detalhadas sobre uma tarefa específica devem estar em skills especializadas e ser carregadas apenas quando relevantes. Conhecimento do projeto, decisões, documentação e histórico devem permanecer em arquivos/banco consultáveis, não ser copiados integralmente para o prompt permanente.

A documentação do OpenCode descreve o carregamento combinado de instruções globais e de projeto. Portanto, arquivos `AGENTS.md` extensos ou repetidos podem aumentar o contexto inicial em todas as sessões. Verifique o escopo, a ordem, os conflitos e a duplicação dos arquivos reais.

### 4.2 Context Router antes de pesquisar

Avalie a criação de um roteador leve, preferencialmente determinístico quando possível, que classifique a tarefa em categorias como:

- conversa ou pergunta geral: sem recuperação de projeto;
- tarefa de código: recuperação seletiva de arquitetura e símbolos;
- dúvida sobre decisão passada: memória semântica/episódica;
- investigação de dependências: Graphify com escopo restrito;
- execução de procedimento: skill específica;
- diagnóstico de erro: mensagem de erro, stack trace resumido e ocorrências semelhantes.

O roteador deve evitar uma chamada extra de LLM para tarefas que possam ser identificadas por regras simples. Meça o custo de roteamento e o custo evitado; não adicione uma etapa que consuma mais do que economiza.

### 4.3 Orçamento real de contexto

Avalie um orçamento adaptativo de contexto por solicitação. Não use números fixos universais sem conhecer o modelo, a janela, o prompt base e os esquemas de ferramentas carregados.

- Meça o tamanho do prompt fixo, instruções, ferramentas, MCPs e histórico antes de reservar espaço para recuperação.
- Reserve espaço para a resposta, chamadas de ferramentas e margem de segurança.
- Limite a memória recuperada por tokens, não apenas por quantidade de documentos ou caracteres.
- Ajuste o orçamento conforme complexidade e tipo da tarefa.
- Se o orçamento estiver quase esgotado, reduza a recuperação, não remova silenciosamente avisos críticos ou requisitos de segurança.
- Use o tokenizer correspondente ao modelo quando disponível; registre se a contagem for estimada.

A saída do recuperador deve ser compacta, estruturada e suficiente: resumo curto, evidência essencial, referência ao arquivo/registro e identificador para recuperar o original. Evite enviar o documento inteiro quando um trecho localizado resolve a tarefa.

### 4.4 Recuperação híbrida e ranking

Verifique se a combinação de SQL + FTS5 + vetores realmente melhora a recuperação no conjunto de tarefas. Considere:

- SQL para filtros exatos: projeto, repositório, linguagem, tipo de memória, data, versão, estado e permissões.
- FTS5/BM25 para nomes, símbolos, mensagens de erro, classes, funções e termos exatos.
- Vetores para semelhança semântica e paráfrases.
- Fusão de resultados, por exemplo Reciprocal Rank Fusion (RRF), somente se a avaliação demonstrar ganho.
- Reranking adicional apenas se o aumento de qualidade compensar latência e tokens.
- Deduplicação por hash e por similaridade; evitar remover memórias contraditórias que representam mudanças históricas legítimas.
- Limites por fonte e por projeto para que uma fonte não monopolize o contexto.

Não assuma que busca vetorial é superior para toda consulta. Uma pesquisa de nome de função pode ser melhor resolvida por SQL/FTS5, sem gerar embedding.

### 4.5 Memória em camadas e recuperação progressiva

Avalie uma organização hierárquica:

| Camada | Conteúdo | Política de carregamento |
|---|---|---|
| L0 | Identidade mínima do projeto e regras essenciais | Sempre que a tarefa pertencer ao projeto; tamanho muito pequeno |
| L1 | Resumo de arquitetura e módulos | Sob demanda por projeto |
| L2 | Serviços, dependências, decisões e relações relevantes | Sob demanda por tarefa/área |
| L3 | Símbolos, trechos de código, evidências e procedimentos | Sob demanda e com limites |
| L4 | Histórico original, logs e documentos completos | Apenas quando houver necessidade de inspeção |

Diferencie memória semântica (fatos), episódica (eventos e experiências), procedural (como fazer) e memória de trabalho (tarefa atual). Não misture esses tipos num único índice sem filtros e políticas distintas.

### 4.6 Resumos progressivos e consolidação

Avalie consolidar registros repetidos em resumos de projeto/módulo, preservando links para as fontes originais. Uma consolidação precisa:

- identificar duplicatas e quase duplicatas;
- distinguir fato atual de histórico obsoleto;
- detectar contradições;
- preservar data, fonte, escopo e grau de confiança;
- manter rastreabilidade até os registros originais;
- exigir revisão quando a consolidação puder apagar uma decisão ou exceção importante.

Não sobrescreva fatos conflitantes por simples recência. Considere estados como `active`, `superseded`, `archived`, `needs_review`.

### 4.7 Compactação da sessão versus tamanho fixo

Verifique a configuração e o comportamento de compactação da versão instalada do OpenCode. Compactação pode resumir histórico antigo, mas não resolve um request cujo tamanho excessivo vem principalmente de instruções permanentes, ferramentas e esquemas MCP. Recomendar reduzir o contexto fixo antes de depender mais de compactação.

Não desative compactação automática sem motivo e sem entender os efeitos. Compare `compaction.auto`, `compaction.keep.tokens` e `compaction.buffer` com o modelo e o padrão de uso reais.

### 4.8 Cache de prompt do provedor

Avalie se a configuração e o provedor suportam prompt caching e quais partes do prompt permanecem estáveis entre chamadas. Mantenha um prefixo estável e evite reorganizar instruções, schemas ou metadados sem necessidade.

**Atenção:** cache de prompt não significa que os tokens deixaram de ser enviados nem que o volume de contexto foi reduzido. Registre tokens de entrada em cache separadamente e avalie o efeito em custo/latência conforme a política do provedor.

Não habilite automaticamente o recurso de warming/keep-alive. Ele pode realizar chamadas reais ao modelo, consumir tokens e gerar custos. Só considere sua utilização com medição, justificativa econômica e aprovação.

### 4.9 Ferramentas, MCPs e agentes

- Inventarie todos os MCPs e seus schemas de ferramenta.
- Identifique ferramentas duplicadas, não utilizadas ou excessivamente abrangentes.
- Verifique se ferramentas retornam saída limitada, paginada e resumida.
- Verifique se há operações `read/search/summary` separadas de operações de escrita.
- Use permissões mínimas e agentes somente leitura para auditorias/revisões.
- Não crie um agente para cada pequena operação. A delegação só vale quando reduz erro, tempo ou contexto total, considerando também o custo da chamada do subagente e a resposta devolvida.
- Skills devem ter descrição curta, gatilhos precisos e conteúdo completo carregado sob demanda. Evite descrições genéricas que façam o agente carregar muitas skills.

## 5. Banco de dados local: desempenho, integridade e manutenção

Audite o schema e as consultas reais antes de sugerir alterações.

### 5.1 Modelagem e separação de responsabilidades

Avalie se faz sentido manter entidades/tabelas lógicas distintas para:

- projetos e repositórios;
- memórias e sua classificação;
- chunks e referências às fontes;
- embeddings e metadados do modelo;
- índice FTS5;
- decisões técnicas;
- procedimentos;
- entidades e relacionamentos, quando não forem responsabilidade exclusiva do Graphify;
- resumos hierárquicos;
- cache de embeddings;
- logs de recuperação e avaliação.

Não crie tabelas apenas por estética. Cada tabela deve ter uma função, chaves, índices, política de atualização e justificativa de consulta. Evite armazenar o mesmo corpo integral em várias tabelas. Utilize IDs estáveis e referências às fontes originais.

### 5.2 Integridade, concorrência e durabilidade

Verifique:

- `PRAGMA integrity_check` em modo somente leitura ou cópia de trabalho, se houver dúvida sobre segurança;
- chaves estrangeiras e suas verificações;
- transações e atomicidade na gravação de memória + FTS + vetor;
- comportamento se a geração de embedding falhar no meio de uma gravação;
- concorrência entre OpenCode, MCP e rotinas de indexação;
- configuração de journal/WAL, `busy_timeout`, sincronização e checkpoint;
- migrações versionadas e reversíveis;
- tratamento de corrupção e recuperação a partir de backup;
- consistência entre linhas SQL, linhas FTS5 e vetores.

Não altere PRAGMAs nem execute `VACUUM`, `REINDEX`, checkpoint ou migração na auditoria. Proponha ajustes apenas após medir e testar em cópia.

### 5.3 Indexação e chunking

Verifique se a indexação é incremental e orientada a mudanças, usando hash do conteúdo e metadados da versão da fonte. Não reprocese arquivos sem alteração.

Avalie chunking por estrutura semântica, não apenas janelas arbitrárias: função/classe, seção de documentação, decisão ou procedimento. Preserve caminho, símbolo, intervalo de linhas, projeto, linguagem, hash, data e relação com o documento pai.

Evite:

- chunks muito grandes que excedam a capacidade do embedding;
- chunks minúsculos sem contexto;
- sobreposição excessiva;
- indexar binários, build outputs, dependências vendorizadas, diretórios temporários e artefatos gerados sem justificativa;
- armazenar conteúdo sensível, credenciais ou `.env`.

### 5.4 Modelo e cache de embeddings

Se `intfloat/multilingual-e5-small` estiver sendo usado, confirme no modelo e código efetivos:

- dimensão efetiva dos vetores (a proposta anterior indicava 384);
- prefixo `query: ` para consultas e `passage: ` para documentos, se aplicável à versão usada;
- truncamento/comprimento máximo do modelo;
- normalização e métrica de distância adotadas;
- mesmo modelo e configuração na indexação e na consulta;
- idioma e qualidade de recuperação em português e no vocabulário técnico do repositório;
- licença, versão, origem e checksum dos artefatos.

A proposta de cache de embeddings deve usar chave que inclua pelo menos hash do conteúdo, modelo, versão, dimensões, configuração de pré-processamento e prefixo/tipo de entrada. Não reutilize embeddings entre modelos ou configurações incompatíveis. Registre taxa de acerto do cache.

### 5.5 Extensão vetorial SQLite

Identifique exatamente a extensão instalada, versão, método de instalação, compatibilidade binária e comportamento real. Não presuma que qualquer extensão chamada “SQLite Vector” seja `sqlite-vec`.

Se for `sqlite-vec`, considere que o projeto declara estado pré-v1 e possibilidade de breaking changes. Verifique compatibilidade, estabilidade da versão fixada, estratégia de backup, limitações de consulta, comportamento de exclusão e desempenho no volume real. Não assuma que existe índice ANN, que a consulta é sublinear ou que a busca vetorial será rápida em qualquer escala: meça a complexidade e latência na versão instalada.

Avalie se a extensão é apropriada ao volume, à plataforma e à criticidade do ambiente. Mantenha fallback lexical/SQL se o carregamento da extensão falhar.

### 5.6 Cache, retenção e sustentabilidade

- Deduplicar arquivos e conteúdos por hash antes de gerar embeddings.
- Reindexar apenas arquivos alterados.
- Não recalcular embeddings quando apenas metadados irrelevantes mudarem.
- Separar dados ativos, obsoletos e arquivados.
- Definir política de retenção e remoção de dados sensíveis.
- Limitar crescimento de logs e histórico; preferir métricas agregadas quando detalhes não forem necessários.
- Medir tamanho de banco, tamanho do índice vetorial, crescimento mensal e custo de backup.
- Verificar backup consistente do banco e de quaisquer artefatos de índice/modelo necessários, com restauração testada em cópia.
- Evitar tarefas recorrentes de manutenção que consumam CPU/energia sem benefício demonstrado.

## 6. Graphify: fronteira com a memória vetorial

Avalie o Graphify instalado e como ele é consultado. A proposta é usar Graphify como índice estrutural do código e SQLite como memória factual/semântica/histórica. Não duplique indiscriminadamente o grafo em SQLite se Graphify já é a fonte apropriada para aquela relação.

Verifique:

- o produto e repositório exatos (não confundir projetos homônimos);
- versão/commit e método de instalação;
- se a instalação CLI local realmente criou o grafo esperado;
- se existe conexão MCP separada e se ela funciona;
- quais repositórios foram indexados e em que revisão;
- se a indexação é incremental, determinística e reproduzível;
- se resultados incluem evidência, arquivo/linha e explicação das relações;
- limite de nós, vizinhos, profundidade e tamanho retornado;
- dados redundantes com busca local, FTS5 ou vetores;
- impacto sobre tokens, latência e atualização do grafo.

Proponha uma regra de uso: primeiro consultar o grafo de forma estreita para símbolos e dependências diretamente relacionados à mudança; expandir apenas se a tarefa ou os resultados exigirem. Evite sempre anexar um grafo inteiro ao prompt.

## 7. Caveman: avaliação por componente, não por marca

Não trate “Caveman” como um único recurso. Identifique a versão e o caminho de integração efetivo e separe:

1. **Response skill:** orienta a resposta gerada a ser mais concisa. Isso não equivale, por si só, a comprimir o contexto de entrada já enviado ao modelo.
2. **Hooks/plugins:** executam em eventos do agente e podem afetar contexto, chamadas ou saídas. Revisar código, permissões, atualização, compatibilidade e efeitos colaterais.
3. **Engine/proxy/runtime:** pode transformar ou comprimir payloads, mas precisa de testes de preservação semântica, recuperação do original, contabilização real de tokens, tratamento de erros e compatibilidade com o provedor.
4. **MCP shrink/recovery:** pode acrescentar ferramentas e schemas ao contexto, além de introduzir uma superfície adicional de execução. Medir o overhead e auditar origem, permissões e tratamento de dados.

Para cada componente, registre: instalado/ausente, versão/commit, licença, arquivos e executáveis acionados, acesso à rede e filesystem, permissões, dados processados, logs, atualizações e rollback.

Não recomende hooks, proxy ou MCP apenas porque uma skill de resposta funciona. A skill de resposta pode melhorar a concisão textual, mas não deve ser contabilizada como redução comprovada de tokens de entrada. Qualquer afirmação percentual precisa ser medida em tarefas reais, com comparação controlada e qualidade equivalente.

## 8. Segurança e governança

Avalie os seguintes pontos:

- Não gravar segredos, chaves, tokens, cookies, variáveis de ambiente ou credenciais em memória, embeddings, logs e Graphify.
- Exclusão de arquivos e diretórios sensíveis no indexador.
- Controles de acesso por projeto/repositório, especialmente se diferentes clientes, empresas ou repositórios compartilham o mesmo banco.
- Separação de dados corporativos e pessoais; não misturar workspaces sem política explícita.
- Armazenamento local não significa automaticamente armazenamento seguro: verificar permissões de arquivo, criptografia de disco, backup, acesso de processos e sincronização em nuvem.
- Política para retenção, remoção e correção de memórias incorretas.
- Sanitização de conteúdo recuperado e resistência a prompt injection em documentos, issues, comentários, logs e resultados de ferramentas.
- Não tratar conteúdo recuperado do banco, grafo ou web como instrução privilegiada. Ele é dado não confiável, exceto regras explicitamente aprovadas.
- Menor privilégio para MCPs e agentes; operações de leitura separadas de escrita; confirmação para ações destrutivas.
- Pin de versões/commits, lockfiles, verificação de checksums quando possível e revisão da cadeia de suprimentos.
- Auditoria de hooks, binários, scripts de instalação e chamadas de rede.
- Backup com acesso controlado e procedimento de restauração.

Classifique risco e impacto. Não aprove uso corporativo apenas com base em licença open-source ou no fato de o banco ser local.

## 9. Performance e dimensionamento

Estabeleça o perfil do ambiente real: sistema operacional, CPU, RAM, armazenamento, versão SQLite, volume de documentos, número de chunks/vetores, tamanho do grafo, quantidade de projetos e número de processos concorrentes.

Quando for seguro e possível, proponha benchmarks em uma cópia dos dados. Não execute testes pesados no banco de produção.

Meça pelo menos:

- latência de consulta SQL, FTS5 e vetorial;
- latência do Context Router;
- tempo de geração de embedding e taxa de cache hit;
- tempo de indexação inicial e incremental;
- p50/p95 de recuperação e montagem do contexto;
- tamanho do banco, índices, grafo e backup;
- CPU/RAM durante indexação e consulta;
- número de chamadas de ferramentas/modelos por tarefa;
- taxa de resultados duplicados, irrelevantes e desatualizados.

Não proponha otimizações prematuras sem identificar primeiro o gargalo. Diferencie latência de I/O, CPU, inferência de embedding, busca, serialização MCP, chamadas do modelo e tempo de ferramentas externas.

## 10. Avaliação objetiva de qualidade e economia

Não afirme que a arquitetura economiza tokens sem medir. Proponha um conjunto de tarefas representativas em português e inglês, incluindo:

1. pergunta simples sem necessidade de memória;
2. recuperar decisão arquitetural antiga;
3. localizar solução de erro já visto;
4. implementar mudança pequena em um módulo;
5. avaliar impacto de uma alteração entre módulos com Graphify;
6. consultar procedimento/skill;
7. tarefa longa com histórico e compactação;
8. pergunta com termos exatos e nomes de símbolos;
9. pergunta semanticamente equivalente com outras palavras;
10. consulta sem resultados relevantes (para medir falsos positivos).

Compare ao menos três cenários, se possível:

- **Baseline:** OpenCode sem recuperação externa adicional, usando a configuração atual mínima.
- **Atual:** fluxo e ferramentas que realmente estão instalados.
- **Proposto:** fluxo otimizado, inicialmente em protótipo/cópia, sem alterar o ambiente principal.

Mantenha constante, tanto quanto possível, modelo, versão, tarefa, instruções relevantes, temperatura/parâmetros, estado do repositório e critério de sucesso.

### Métricas mínimas

| Métrica | Definição |
|---|---|
| Input tokens | Tokens de entrada realmente enviados, se informados pelo provedor |
| Cached input tokens | Tokens servidos de cache, reportados separadamente |
| Output tokens | Tokens gerados |
| Total tokens por tarefa | Entrada + saída; detalhar chamadas intermediárias e subagentes |
| Custo | Custo real ou estimativa transparente por categoria de token e chamada |
| Latência | Tempo total e por etapa, p50/p95 quando houver amostra suficiente |
| Retrieval precision@k | Proporção dos resultados recuperados que são úteis |
| Recall@k | Proporção das fontes relevantes conhecidas encontradas |
| Answer quality | Correção, completude, aderência e regressões, avaliada com rubrica consistente |
| Tool calls | Número e tipo de chamadas de ferramenta/MCP/subagente |
| Cache hit rate | Embeddings reutilizados / tentativas de reutilização |
| Stale/duplicate rate | Resultados obsoletos/duplicados sobre o total recuperado |
| Context overhead | Tokens fixos de instruções, schemas e ferramentas antes do histórico/recuperação |

Calcule economia por tarefa e por categoria:

`economia_percentual = (tokens_baseline - tokens_candidato) / tokens_baseline * 100`

Apresente também diferenças de custo e qualidade. Uma redução de tokens que gere respostas piores, mais chamadas, maior latência ou correções posteriores não deve ser considerada melhoria líquida.

## 11. Arquitetura-alvo a avaliar (não implementar automaticamente)

Considere esta arquitetura como hipótese de referência e adapte-a às evidências:

1. **OpenCode / agente principal:** coordena a tarefa e mantém instruções permanentes mínimas.
2. **Context Router:** decide se precisa recuperar memória, Graphify, arquivos ou skills.
3. **Memory Service local:** uma API/MCP pequena, com operações de leitura e escrita claramente separadas.
4. **SQLite:** fonte local de memórias, fatos, decisões, metadados, FTS5, cache e métricas.
5. **Vector extension:** somente para consultas semânticas em que melhora o resultado; versão fixada e testada.
6. **Embedding worker:** local, incremental, com cache por hash e possibilidade de reprocessamento versionado.
7. **Graphify:** fonte estrutural específica para relações do código; consulta estreita e sob demanda.
8. **Skills:** procedimentos especializados e carregados sob demanda.
9. **Caveman:** opcional e isolado por componente, ativado somente se medição e auditoria justificarem.
10. **Context Assembler:** filtra, faz ranking, deduplica, resume, mede tokens e inclui referências rastreáveis.
11. **Observabilidade:** métricas de tokens, latência, qualidade, falhas e crescimento do banco.
12. **Maintenance:** consolidação, expiração, arquivamento, backup e reindexação incremental, fora do caminho crítico da requisição sempre que possível.

### Fluxo esperado

```text
Solicitação do usuário
        |
        v
Classificação leve da tarefa
        |
        +---- tarefa sem contexto externo necessário ----> resposta normal
        |
        v
Context Router
        |
        +--> SQL/FTS5 (fatos e termos exatos)
        +--> Vetores (semântica, somente se necessário)
        +--> Graphify (estrutura do código, somente se necessário)
        +--> Skills (procedimento aplicável, sob demanda)
        |
        v
Ranking + deduplicação + verificação de escopo/fonte
        |
        v
Context Assembler com orçamento real de tokens
        |
        v
Agente principal / ferramentas / subagentes estritamente necessários
        |
        v
Resposta + fontes e evidências
        |
        v
Persistência seletiva de novos fatos/decisões úteis
        |
        v
Consolidação e manutenção em processo separado
```

Avalie se esta separação cria complexidade excessiva para o tamanho real do ambiente. Uma arquitetura menor, com menos processos e integrações, pode ser mais eficiente e sustentável.

## 12. Fontes oficiais para validar comportamento e versões

Use estas fontes como ponto de partida, mas confirme se correspondem à versão instalada e registre a data da consulta:

- OpenCode — configuração, MCP, permissões, agentes e compactação: https://opencode.ai/docs/config/
- OpenCode — instruções e escopo de `AGENTS.md`: https://opencode.ai/docs/instructions/
- OpenCode — skills e carregamento sob demanda: https://opencode.ai/docs/skills/
- OpenCode — agentes e permissões: https://opencode.ai/docs/agents/
- OpenCode — compactação e limitações: https://opencode.ai/docs/compaction/
- OpenCode — prompt cache warming, custos e chamadas extras: https://opencode.ai/docs/warming/
- Graphify — repositório e documentação: https://github.com/Graphify-Labs/graphify
- SQLite-vec — repositório, estado do projeto e limitações: https://github.com/asg017/sqlite-vec
- Multilingual E5 Small — modelo, prefixos e limitações: https://huggingface.co/intfloat/multilingual-e5-small
- Caveman — modelo de componentes: https://github.com/JuliusBrussee/caveman/blob/main/docs/technical/product-model.md
- Caveman — diferenças entre skill, hooks e plugins: https://github.com/JuliusBrussee/caveman/blob/main/docs/technical/skills-hooks-and-plugins.md

Não use um resultado de pesquisa antigo como evidência de que a versão atual instalada está vulnerável ou segura. Verifique release/commit, changelog, dependências e código efetivamente utilizados.

## 13. Formato obrigatório do relatório

Entregue o relatório em português do Brasil, com estas seções:

### A. Resumo executivo

- Estado geral da arquitetura encontrada.
- Os três maiores gargalos prováveis, com evidência.
- As três melhorias de maior retorno.
- Riscos que exigem atenção antes de uso corporativo.
- O que não foi possível verificar.

### B. Inventário e fluxo real

Inclua a tabela do inventário e um diagrama do caminho real da solicitação. Marque claramente integrações configuradas mas não comprovadas em funcionamento.

### C. Validação das propostas

Para cada proposta deste documento, use uma das classificações:

- **VALIDADA:** evidência suficiente de que é apropriada e aplicável ao ambiente.
- **VALIDADA COM RESSALVAS:** conceito correto, mas depende de condição, ajuste ou teste.
- **NÃO VALIDADA:** evidência contradiz a proposta ou a implementação está incorreta.
- **NÃO VERIFICÁVEL:** faltam acesso, dados, métricas ou testes.
- **NÃO RECOMENDADA:** custo/risco/complexidade supera o benefício esperado.

Para cada item, explique o motivo, evidência e consequência prática. Separe validade do conceito de funcionamento da implementação.

### D. Gargalos e brechas de melhoria

Organize em: contexto/tokens, recuperação, banco de dados, Graphify, Caveman, OpenCode/configuração, desempenho, segurança e manutenção.

### E. Recomendações priorizadas

Use uma matriz:

| Prioridade | Melhoria | Problema resolvido | Benefício esperado | Custo de implementação | Risco | Dependências | Como medir |
|---|---|---|---|---|---|---|---|

Priorize por impacto real, não por sofisticação. Distinga quick wins de alterações estruturais. Não atribua percentuais sem benchmark.

### F. Arquitetura-alvo recomendada

Apresente o fluxo revisado, componentes que devem permanecer, ser simplificados, substituídos, isolados ou removidos. Indique explicitamente quais integrações são opcionais.

### G. Plano de validação e benchmark

Descreva casos de teste, baseline, métricas, como comparar qualidade, tokens, custos e latência e quais resultados seriam critérios para aprovar cada melhoria. Use testes em cópia quando houver risco de escrita.

### H. Plano de implementação em fases

Sugira fases pequenas e reversíveis, por exemplo:

1. medir e corrigir contexto fixo;
2. limitar e melhorar a recuperação;
3. adicionar avaliação de qualidade e métricas;
4. ajustar banco/cache/indexação;
5. integrar Graphify de forma seletiva;
6. avaliar cada componente Caveman isoladamente;
7. automatizar manutenção e retenção.

Não implemente as fases nesta execução.

### I. Decisões que exigem aprovação humana

Liste qualquer ação que envolva rede, instalação, atualização, escrita no banco, mudança de configuração, hooks, proxy, política de dados, retenção ou custo financeiro.

## 14. Critério final de sucesso

A auditoria só estará concluída quando responder com evidências às seguintes perguntas:

1. O que realmente é carregado no contexto inicial de cada sessão?
2. Quanto desse contexto é fixo e quanto varia por tarefa?
3. Quais MCPs, tools, agentes e instruções adicionam mais overhead?
4. Quando e por que o sistema consulta cada memória/fonte?
5. A busca híbrida supera a busca isolada em qualidade e custo?
6. Como impedir resultados duplicados, desatualizados, irrelevantes ou fora do escopo do projeto?
7. Como limitar o conteúdo recuperado por orçamento real de tokens?
8. Qual é o custo de indexar, armazenar, consultar, atualizar e manter os dados?
9. Como garantir consistência, backup, restauração, retenção e exclusão?
10. Graphify agrega informação estrutural que o banco vetorial não oferece, sem duplicar o contexto?
11. Qual componente Caveman, se algum, entrega benefício mensurável sem risco desproporcional?
12. Qual é a economia líquida medida, mantendo a qualidade das respostas?
13. Qual é a arquitetura mínima que resolve o problema sem excesso de serviços, agentes e dependências?

**Entregue primeiro o diagnóstico. Não faça alterações. Não conclua que a arquitetura é boa apenas porque as ferramentas estão instaladas. O resultado esperado é uma avaliação crítica, reproduzível, baseada em evidências e com um plano de melhoria incremental.**
