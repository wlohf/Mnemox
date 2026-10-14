# D1 progress: persisted user-approved study plans (2026-10-14)

- Added Alembic 20261014_55, study_plan_proposals domain model, user ownership, 7-day expiration, partial unique index for one pending material draft per user, and fields plan_weekdays and plan_per_session on Goal.
- Added service create_material_proposal, preview_plan, confirm_plan, dismiss_plan and authenticated /api/plan-proposals/{id}, /preview, /confirm, /dismiss endpoints.
- GET is read-only even for expired proposals; returns effective expired status. The explicit mutation endpoints refuse expired proposals.
- Only confirm writes Goals and Tasks; it requires an Idempotency-Key UUID, current revision, and SHA-256 preview hash. Repeated confirmation returns the stored result, the receipt replays exact identical requests, and a changed source chapter or an intervening goal causes 409.
- Preview has no Goal/Task writes, checks ownership and chapter selection, stores full dated task list, and confirms by recomputing that list rather than trusting the client.
- New HTTP test covers all user-scoped operations, two-user isolation, expired/dismissed/stale drafts, missing preview and idempotency header, exact resulting dates and replay.
- Isolated SQLite Alembic upgrade reaches 20261014_55; isolated PostgreSQL 16 upgrade reaches 20261014_55 and partial unique index present. Backend regression: 36 passed + 8 subtests.
- Important: material analysis still uses legacy immediate Goal/Task creation at this checkpoint. Do NOT deploy this commit by itself; the next checkpoint is the D1 / LP4 material endpoint switch and frontend proposal UI. No production volume or service changed.
