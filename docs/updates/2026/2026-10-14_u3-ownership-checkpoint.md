# 6.3 U3 - ownership and migration safety checkpoint

2026-10-14. Implemented the first non-destructive part of U3.

- Alembic 20261014_51 adds nullable output_evaluations.user_id, backfills using Task/Goal and Material, fails on conflicting owners, preserves ownerless historical rows for manual adjudication.
- New evaluations supply user_id; A02 later extends attempt history and evidence records.
- services/account_data_graph.py classifies the entire 96-table metadata dynamically: 88 owned, 5 global, 3 special (user root, retained scrubbed account audit, review schedule merge audit). It validates physical-table coverage, multi-owner FK agreement, soft note-links, detached history, and explicit secrets exclusions before any user-scoped export or delete.
- test_every_table_is_classified and guards for sensitive columns, legacy backfill, cross-owner links, orphan cases: 9 tests passed in SQLite.
- Next gate: safe streaming export and persistent deletion-intent journal; no deletion API is enabled by this checkpoint.
- The user already approved D4. External projections and backups must be verified before reporting deletion complete; production deletion and deployment have NOT been executed.
