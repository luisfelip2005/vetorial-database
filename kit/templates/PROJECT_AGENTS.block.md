<!-- BEGIN OPENCODE KNOWLEDGE STACK PROJECT -->
## Project knowledge stack

- Graphify is the structural map of this codebase. Use focused queries for relationships, dependencies and impact; confirm results in source files.
- The local SQLite vector memory indexes only curated documents under `knowledge/`. Use it for durable explanations/decisions, not exact symbol lookup or live transactional facts.
- Use `rg`/LSP for literal and symbol searches. Do not duplicate the same question across Graphify, vector memory and `rg` unless the first result leaves a meaningful gap.
- Keep `knowledge/` free of secrets and private data. Reindex only curated documentation; do not automatically index the full repository.
- Derived indexes are rebuildable. The source code and canonical documents remain the source of truth.
<!-- END OPENCODE KNOWLEDGE STACK PROJECT -->
