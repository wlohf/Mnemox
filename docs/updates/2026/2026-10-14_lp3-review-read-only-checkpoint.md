# 2026-10-14 | LP3 pure read, unified review due count and one-time legacy backfill

Implemented and tested in disposable databases, not deployed.

- Removed both lazy insert paths from GET /api/review/tasks. No GET review scheduled event or unexpected ReviewSchedule insertion remains. Scope=due filters pending due reviews only, consistent with the badge; scope=all includes the history.
- One centralized services/review_due_count.py definition is now called by /api/review/due-count, /api/learning/dashboard and the Coach review collector. Both consumers that need review details use the same pending/not archived/due predicate.
- Alembic 20261014_53 archives only untouched pending zero-repeat chapter reviews with NO completed owned task and NO owned study session. History and reviewed schedules are preserved; no rows are deleted. Existing wrong-question rows missing a review schedule are migrated once instead of via GET.
- Demo seed now creates a real completed study session for its otherwise unsubstantiated sample chapter review.
- tests/test_lp3_review_read_only.py counts every physical table before/after GET /review/tasks, /review/due-count and /learning/dashboard and checks consistent counts across Coach and three endpoints with two users.
- tests/test_lp3_migration.py covers unread vs task-completed vs session-evidenced vs previously reviewed, plus existing and missing wrong-question schedules, in isolated SQLite. Real PostgreSQL 16 one-time disposable Docker migration from 52 to 53 with fixture data also verified archiving and wrong-question backfill.
- 43 LP3, LP1, review scheduler, learning recommendations and English demo seed tests passed. No production migration executed. Full all-route read-only audit is kept for the formal Step 7 suite; some GETs still intentionally lazy-create settings and need explicit whitelist documentation.
