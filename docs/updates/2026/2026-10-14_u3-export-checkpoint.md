# 6.3 U3 - Data export checkpoint

2026-10-14, second commit in U3. The export half is implemented; destructive
account erasure is not enabled by this checkpoint.

- Alembic 20261014_52 adds account_exports, durable statuses and a partial
  unique index preventing multiple queued/running exports for one user.
- POST/GET /api/account/export and owner-only, expiring download route;
  3 per 24 hours; export worker with bounded concurrency, maximum input size,
  snapshot-based JSONL and atomic ZIP publication.
- Archive includes per-user table JSONL (excluding auth token tables and
  protected credentials), bilingual manifest, standalone Markdown notes,
  original material uploads and user image files. Source file paths are
  constrained to uploads; cross-user links and ownerless legacy data block
  exports rather than leaking a neighbour's content.
- Status notifications use kind=account. Startup/periodic maintenance prunes
  expired downloads and marks stale exports failed so a retry is possible.
- New account settings UI supports start, in-progress, ready download, failure.
- SQLite API tests: two user isolation, ZIP contents, secret masking, limit and
  file expiry, restart recovery, traversal and symlink rejection. 5 tests pass.
- PostgreSQL 16 disposable container: upgraded 51 to 52, verified index and
  schema head; no actual user data or production DB was accessed.
- U1, U2, and U3-related combined 40 backend regression tests passed;
  frontend TypeScript, ESLint, production build and i18n audit passed.
- Next: D4 persistent deletion intent, cross-store cleanup and backup
  retention / pre-restore replay. Those are separate from export completion.
