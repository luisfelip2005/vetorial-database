---
description: Transforma o conhecimento durável desta sessão em documento em knowledge/, indexa e valida.
---

Objetivo: capturar o que esta sessão aprendeu, sem ruído. Trabalhe no projeto atual.

## 1. Procure candidatos, citando evidência da sessão

| Evidência | Destino |
|---|---|
| Decisão tomada, com alternativas descartadas e motivo | `knowledge/decisions/adr-<n>-<slug>.md` |
| Causa não óbvia de bug ou comportamento estranho | `knowledge/runbooks/<slug>.md` (seção Diagnóstico) |
| Procedimento que funcionou (deploy, backup, rollback, rotação) | `knowledge/runbooks/<slug>.md` |
| Contrato externo, payload, erro de integração | `knowledge/apis/<slug>.md` |
| Como um subsistema funciona, descoberto lendo vários arquivos | `knowledge/architecture/<slug>.md` |

Descarte candidato que seja: detalhe visível no código, estado transitório, segredo, dado pessoal, valor volátil ou conversa sem conclusão.

## 2. Verifique duplicata antes de propor

```bash
ks search "<tema>" --top-k 3
```

Se já existir documento cobrindo o assunto, proponha atualizar o existente em vez de criar outro.

## 3. Apresente a proposta e espere aprovação

Mostre: caminho, título, 3 linhas de resumo, seções previstas e o que ficou de fora. Não escreva nada antes do "sim".

## 4. Escreva no padrão

- `# Título` na primeira linha.
- Seções `##` que nomeiam o assunto.
- Parágrafo autocontido: o chunk pode ser lido sozinho, sem "ele" ou "isso" ambíguo.
- Termos que você digitaria na busca: nome do serviço, sigla, comando, erro literal.
- 200–800 palavras.
- Só números e fatos que a sessão comprovou. Nada inventado.

## 5. Indexe e valide

```bash
ks index
ks stats
ks search "<título do documento>" --top-k 2
```

## 6. Reporte

Caminho criado, quantidade de chunks e resultado da busca de verificação.

## Limites

Nunca escreva em `knowledge/` sem aprovação. Nunca inclua segredo, token, dado pessoal ou conteúdo de `.env`. Não use `--prune`.
