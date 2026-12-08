# 2026-10-14 — D1 Coach study-plan proposal checkpoint

## Implementation

- Registered the `propose_study_plan` Coach `write_draft` tool with strict nested 1–3 alternative schemas and user-only material/goal/chapter checks. Long-term planning is explicitly routed through this tool; `create_goal_tasks` is reserved for a few already-agreed tasks.
- `create_action_draft` now creates an associated `StudyPlanProposal(source='coach')` atomically, storing conversation/turn/tool-call identity and full dated task lists. No Goal/Task is created during this tool call. The SSE/history tool receipt contains only a compact option summary and proposal ID, rather than echoing huge task lists back to the model.
- Supports chapter-schedule options (deterministic `build_schedule`) and custom project/task options without a material. Allows user to compare alternatives and adjust the timetable for chapter options, or goal title only for custom tasks. Always revalidates owner/local-day/source revisions and recomputes the chosen plan on confirm.
- The shared plan API checks revision, hash and idempotency before creating Goals/Tasks. Old revised cards are superseded; cross-material stale proposals cannot write. A Coach plan cannot use the generic `action-drafts/{id}/confirm`, and generic "Confirm all" explicitly excludes Coach study plans. The card's dismissal dismisses its linked plan too.
- Added `PlanProposalCard` to conversation messages, with full `PlanProposalSheet` review, status, dismissal, bilingual labels, and progress/history integration. Switching from chapter to custom alternatives updates the appropriate form fields; old preview cannot be confirmed; source material handoffs to the Coach include the exact material ID.
- Secured concurrent drafting with the user mutation lock. Tests include 30-item proposal compact receipts, same tool ID replay, parallel proposals, renamed existing goals, foreign-user IDs, stale dates, mixed options, and confirmation idempotency. `ChatActionDraft` timestamps include UTC offset.

## Verification

- Targeted broad backend suite: **139 passed, 4 subtests passed** (8 existing warnings), covering Coach HTTP and turn-stream runtime, authorization, D1 plans, learning entrypoints and chat persistence.
- Frontend: **499 tests passed in 77 files**, TypeScript, ESLint, i18n audit (2522 strings), and production build all pass.
- No real-provider/model end-to-end test, production deployment, live database migration or GitHub push performed.
- Remaining work after this checkpoint: finish the F1 learning-entry continuity (Plan -> Chapter -> StudySession), update 6.5 strict E2E verification, run a real-provider test when a safe test environment is available; uncommitted user-authored design docs were not modified.
