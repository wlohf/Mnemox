# 2026-10-14 | LP4 deterministic long-source outline checkpoint

Scope: source parser and chapter offset migration only. NOT integrated into the old direct-goal-creation pipeline; that pipeline must be replaced with the D1 confirmed-preview contract before activation. No production deployment.

- services/material_outline.py finds full-text headings from Markdown/txt, Word Heading and outline styles, PDF bookmarks (first two levels), and sequential numbered Chinese/English chapter headings. It skips fenced code blocks, resolves table-of-contents duplicates, prefers a chapter grouping with 3+ entries, and explicitly flags truncation above 60.
- For Word/PDF the parser only opens files within the owned uploads directory, rejects symlinks/outside paths, and uses the existing killable 20s subprocess boundary. Source offsets are matched against the stored Material.content rather than blindly assuming the extraction from a file is bit-identical. PDF can fall back to identified page beginnings when bookmark names differ.
- Uses start/end character offsets covering each chapter, including the final chapter through the end of source text. AI chapter fallback input can include up to 4k directory characters plus eight evenly spaced 800-character excerpts, including the source tail, bounded to 12k.
- Alembic 20261014_54 adds nullable Chapter.source_start/source_end. SQLite and isolated real PostgreSQL 16 upgraded successfully; existing columns/records are preserved.
- Frontend outlineOf now matches the full Chinese Part-heading token, with title-parity tests.
- Tests include a 100k+ character 30-chapter Markdown, no hallucinated code-fence chapters, TOC duplicate title, Chinese headings, Word and PDF fixtures, page fallback, 60-chapter truncation, sampling of source end, and frontend matching.
- Validation: backend targeted 26 tests; frontend all 75 test files / 488 tests, tsc, lint, bilingual audit, production build passed.
- NEXT release blocker: remove all direct Goal/Task creation from /analyze, /start-learning, /batch-start-learning, write a persisted proposal preview/confirm contract (technical design section 9), then wire this outline parser into analysis. Do not expose analysis before D1 is integrated.
