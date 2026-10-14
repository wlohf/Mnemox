# D1 checkpoint: existing material-bound Goal uses a review-before-write proposal

- `POST /api/goals/{goal_id}/plan` no longer creates weekly tasks or writes schedule settings; it validates goal ownership and returns a `goal_replan` StudyPlanProposal with only the chapters for this goal that have no existing Task (including other weeks).
- `GoalDialogs.PlanDialog` opens the shared `PlanProposalSheet` for material-bound goals. This is where the user can compare schedules, adjust weekdays, session length, start/deadline, select chapters and inspect every dated task before confirmation. Material-free Goal manual task authoring remains unchanged.
- `PlanProposalSheet` confirm is the only mutation path. Existing Goal title changes made in the preview now apply only on successful confirm (recording goal.updated); pending previews never rename the Goal. Default goal title for a material-bound existing goal is its actual title, not a fabricated new one.
- Subsequent repeated plan requests reuse pending proposal by goal, and after scheduling all chapters return `already_planned`. Changed existing Goal sync_version invalidates the old proposal.
- Regression: backend 64 tests + 4 subtests passed; frontend Vitest 76 files / 491 tests passed; TypeScript, ESLint, i18n audit and production build passed.
- No production database or deployment modified. Remaining D1 surface: Progress Engine three bulk actions and Coach propose_study_plan tool + conversation cards; further F1 routes also pending.
