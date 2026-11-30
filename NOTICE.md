# Avisos de terceiros

Este repositório agrega configuração, código de integração e documentação. Componentes de terceiros mantêm suas licenças originais.

| Componente | Origem | Licença |
|---|---|---|
| Caveman | `JuliusBrussee/caveman` | Apache-2.0 |
| Graphify | `Graphify-Labs/graphify` (PyPI `graphifyy`) | Apache-2.0 |
| sqliteai-vector | distribuição PyPI de SQLite-Vector | Apache-2.0 |
| SQLite | sqlite.org | domínio público |
| sentence-transformers | UKPLab | Apache-2.0 |
| transformers | Hugging Face | Apache-2.0 |
| PyTorch | Meta/PyTorch Foundation | BSD-style (ver pacote) |
| MCP Python SDK | modelcontextprotocol | MIT |
| multilingual-e5-small | intfloat / Hugging Face | MIT (ver model card) |

Arquivos copiados de plugins e skills preservam seu conteúdo original. Nenhum código de terceiros foi relicenciado.

O plugin do Caveman não é vendorizado: está pinado pela tag `v5.0.0` e commit `4df9715` em `integrations/caveman/pin.json`. As três skills de estilo usadas no Windows (`caveman`, `ultracave`, `megacave`) são vendorizadas em `kit/templates/caveman/skills/`, com checksums, sob Apache-2.0, e sem scripts. O Graphify é pinado pela versão `0.9.123` do pacote `graphifyy`.

Modelo de embeddings baixado em tempo de instalação (471 MB) não é distribuído aqui.
