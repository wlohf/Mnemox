# 2026-10-14 | D1 study plan schedule builder checkpoint

Implemented in the source repository; pure calculation module only, not activated
against old start-learning endpoints.

- services/study_plan_builder.py defines PlanParams, PlannedTask and PlanOption.
- For each selected chapter it emits exactly one learn task, on user-selected
  weekdays with 1-3 chapters per session; the source offset range yields a
  bounded 15-90 minute estimate when available.
- Default cards: Steady (weekdays, one chapter), Relaxed (M/W/F, one),
  Intensive (daily, two except short sources). With a deadline, adds a
  deadline-based option that uses 1-3 chapters per session and reports lateness
  rather than pretending an impossible deadline can be met. Identical schedules
  are deduplicated and recommendations are localized in Chinese and English.
- Strict validation rejects empty days, duplicate chapter selections, forged
  chapter IDs, per-session outside 1..3, impossible >365-day plans and invalid
  deadlines.
- The returned preview lists the entire exact task set, dates, session count,
  finish date, per-session minutes, and optional deadline lateness/warnings.
- No ORM, DB writes, model-provider calls or side effects exist in this module.
- tests/test_study_plan_builder.py: 11 tests and 8 subtests passed, including
  a 30-chapter source, Tue/Thu adjustments, impossible deadlines and en locale.
- Next release blocker: persisted proposal preview/confirm endpoints and
  migrating ALL direct-writing learning endpoints to consent-first flow.
