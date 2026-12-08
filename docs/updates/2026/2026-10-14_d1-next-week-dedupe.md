# 2026-10-14 | D1 confirmed plan: next-week generation

- Added whole-goal chapter-ID deduplication to next week's task generation, rather than checking only the target week. A previously scheduled chapter is not created a second time even when its task is in a different week.
- Scheduling obeys persisted plan_weekdays (0=Mon ... 6=Sun), or uses the existing plan_study_days_per_week fallback; plan_per_session allows 1-3 chapters on the same study day. No unconditional skipping of weekends.
- Repeated next-week clicks for the same target week are a no-op; user-level mutation lock prevents concurrent double generation. Canonical task.created learning events are recorded for newly generated domain rows.
- Regression: isolated HTTP tests with an 8-chapter book and Sat/Sun study plan, first call creates exactly 4 tasks across the two weekend days, a second call creates zero, whole goal has unique chapter IDs. All-scheduled variant creates zero. Backend subset: 53 passed + 4 subtests.
- Does not touch live data. The first bulk plan authoring route still needs D1 preview-before-write refactor.
