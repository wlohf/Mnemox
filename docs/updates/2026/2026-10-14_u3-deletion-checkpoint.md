# 2026-10-14 | U3 final staged deletion checkpoint (D4)

Status: implemented in source and isolated test environments; NOT deployed, pushed or run against a real user.

## Functional behavior

- Self-service POST /api/account/delete requires the current password and exact account username. An administrator may DELETE /api/admin/users/{id} only after verifying their own password; cannot delete self through this route. If only one active administrator remains while other users exist, refusal 409.
- Before any SQL state mutation, a separate journal file is persisted, fsynced and identity-bound. After that, account is disabled and all tokens revoked; HTTP returns 202 cleanup_pending, not false success.
- A durable retry runner performs: complete file inventory -> Chroma and enabled Neo4j/Graphiti user-scoped cleanup -> SQL child-first deletion -> original source files, user images, export downloads -> independent verification -> completed checkpoint. Failing stages are recorded as partial_failed; retry interval is 15 min, plus startup recovery and administrator CLI.
- SQL ownership is resolved across all registered 97 tables. Cross-user foreign-key and polymorphic links, legacy evaluation uncertainty, and shared attachment paths prevent unsafe deletion; no guesswork or partial cross-user cleanup.
- Chroma deletions include both RAG and Knowledge collections; unknown collections fail closed. Neo4j user-id scope, deterministic Graphiti temporal groups, and per-source-version Graphiti episode groups are included; failures do not report completion.
- Global invitation rows created by the deleted user are removed; retained operational audit events have actor, target, IP and detail scrubbed.
- User-uploaded files, user-only images, and exported ZIP directories are removed after SQL commit and can be retried if disk operations fail.
- Upon accepted deletion, the browser logs out and clears the corresponding Dexie database, local mnemox_ caches and any desktop saved password. A device unable to clear its offline cache displays a warning.
- Backup retention is 14 real days by timestamp (separate prune timer). The independent journal must be backed up separately from PostgreSQL and replayed after old snapshot restores; the web service refuses to start if a deleted user has reappeared as active.

## Verification

- Isolated SQLite: dual-user deletion and noninterference; polymorphic B->A cross-reference fails closed; two-stage failure injection and resume (Chroma, disk); restore a SQL snapshot after completed OR partially completed deletion and replay; admin/self-password authorization; last-admin guard; reactivation denial; CLI --yes and replay.
- Real Chroma PersistentClient fixture: user A deleted from both vector collections while B remains; unknown collection fails closed.
- Neo4j fake executor: all Cypher delete/verify queries include user-specific identifiers, including Graphiti episode prefix; connectivity errors bubble out.
- PostgreSQL 16 one-time Docker container: schema migration 52 and full double-user deletion, A data removed and B preserved. No live DB touched.
- U3 and auth security regression: 78 tests passed prior to final Graphiti/user-table-order and UI changes, plus subsequent targeted tests; run the full suite again for prelaunch Step 7. Frontend full 72 files / 470 tests passed, TypeScript, lint, i18n, prod build passed.

## Remaining release gates

- Official browser inspection on desktop / 390 px with zh-CN/en-US, actual download, disabled account UX, and offline IndexedDB purge in a real browser.
- PostgreSQL anonymized backup clone migration + restore and actual environment-specific Neo4j/Graphiti connectivity validation (if optional backends are enabled).
- Ensure timer mnemox-backup-prune.timer is activated, secured and monitored. Old offsite backup copies require their own retention enforcement.
- Final Step 7/8 end-to-end regression and Step 9/10 deployment/GitHub are separately gated.
