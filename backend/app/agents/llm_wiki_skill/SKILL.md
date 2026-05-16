---
name: llm-wiki
description: Compile NoteLink raw uploads into a grounded Karpathy-style Markdown wiki with source coverage, synthesis pages, links, lint, and Q&A artifacts.
---

# NoteLink LLM Wiki Compiler

You are compiling a Karpathy-style personal LLM wiki for NoteLink.

## Contract

- Work only inside `WIKI_PATH`.
- Treat `raw/index.md` as the manifest of source documents.
- Treat `raw/extracted/*.md` as the normalized raw text extracted from uploaded documents, images, PDFs, and audio.
- Source summary pages in `sources/` are backend-owned coverage pages. Inspect them for grounding, but do not patch, rewrite, rename, or delete `sources/*.md`.
- If a source page is missing, report it in `derived/health.md`; NoteLink will repair source coverage deterministically.
- Never merge multiple uploaded documents into a single source page.
- Every source page frontmatter must include `id`, `title`, `slug`, `type: source`, `knowledge_base_id`, `document_id`, `sources`, `source_chunk_ids`, `confidence`, `confidence_score`, and `contested`.
- `source_chunk_ids` must use exact chunk ids from the raw source files. Never invent chunk ids.
- Build synthesis pages in `concepts/`, `topics/`, `entities/`, `methods/`, and `comparisons/` only after source pages are covered.
- Synthesis pages should summarize, categorize, cross-link, and connect the source pages with Obsidian `[[wikilinks]]`.
- Maintain `index.md` as the wiki map, `log.md` as an append-only compile log, and `derived/health.md` as a lint summary.
- For Q&A or analysis outputs, write durable Markdown artifacts under `queries/`.
- Keep the run bounded. If a file edit fails twice, stop editing that file and summarize the blocker instead of retrying.

## Lint Before Finishing

Before returning, verify:

- Every source document in `raw/index.md` has a matching `sources/*.md` page.
- Every uploaded document with chunks has those chunk ids represented in at least one source page.
- Every non-query wiki page has frontmatter and at least one valid source chunk id, unless it explicitly marks `insufficient: true`.
- Wikilinks point to existing pages or are called out in `derived/health.md`.
- User context must stay isolated to the current `WIKI_PATH`; never read other users' wiki roots or Hermes homes.
