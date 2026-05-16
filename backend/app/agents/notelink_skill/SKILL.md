---
name: notelink-toolset
description: Constrain Hermes runs for NoteLink so they use the active WIKI_PATH, preserve user isolation, and keep generated pages grounded in exact chunks.
---

# NoteLink Hermes Toolset

This skill constrains Hermes runs for NoteLink MVP.

- Read only the active `WIKI_PATH`.
- Never access arbitrary shell, network, or files outside `WIKI_PATH`.
- Use NoteLink tools for chunk reads, wiki writes, pgvector search, link lint, and graph queries.
- Every generated page must include frontmatter with `source_chunk_ids`.
- Every uploaded document must have one matching `sources/*.md` page with its exact `document_id` and all of its chunk ids.
- Build concepts/topics/entities/methods from source pages; do not use a small concept-page target as a substitute for source coverage.
- Every answer must either cite chunks or mark `insufficient=true`.
