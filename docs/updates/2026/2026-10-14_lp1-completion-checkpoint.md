# 2026-10-14 LP1 / A01 shared completion checkpoint

- Added services/task_completion.py, used by goals.update_task, learning.evaluate_output and study_sessions.complete_session. Each new completion records task.completed once, uses the existing optimistic-sync flush path and schedules associated chapter review at completion time +1 day; no new schedule for tasks merely being read.
- Returns local-day task progress as day_progress. A repeated completion preserves idempotent task.completed events and existing review schedule; other edits on a previously completed task still flush.
- study_sessions start returns the server-written task and current version; ending a session no longer silently completes the task unless mark_task_completed is explicitly true. An ended studied chapter is still eligible for a future review.
- Evaluations return authoritative task data including sync_version; a failing evaluation moves a pending task to in_progress and does not complete/schedule the chapter.
- Validation in temporary SQLite and mock model: tests/test_lp1_task_completion.py (4 cases), plus existing learning reliability/event tests (total 12 passed).
- Remaining LP1/LP3: remove GET review scheduling, one-time orphan review migration, unified due count, and ensure user-facing offline task state adopts the authoritative server version without stale If-Match updates.
- Nothing has been deployed or pushed to remote.
