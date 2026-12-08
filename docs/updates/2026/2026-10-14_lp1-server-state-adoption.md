# 2026-10-14 | A01 / LP1 client server-state adoption

- Added sync/adoptServerTask.ts: a transactionally safe way to accept an authoritative server-written task snapshot (id, sync_version, status, timestamps) through the existing goalTasks adapter mapper.
- Does not add an opQueue write. Existing queued edits, conflicted records, absent local tasks, missing server versions, or stale older server responses result in a safe false return, preserving optimistic concurrency.
- The evaluation dialog adopts the task returned by evaluate-output; GoalsPage no longer calls updateGoalTask after evaluation. On starting study, GoalsPage uses the task returned by /api/study-sessions/start rather than sending an outdated second If-Match update.
- Added authoritative task + optional day_progress typed response and task response in StudySessionItem.
- Focused tests cover the successful start, evaluated completion, queued edited record, out-of-order stale response, and missing server version.
- Validation: frontend all 73 files / 479 tests passed, tsc noEmit, ESLint, internationalization audit, production build passed.
- Formal browser test on two devices with a pending local edit is still a Step 7 requirement.
