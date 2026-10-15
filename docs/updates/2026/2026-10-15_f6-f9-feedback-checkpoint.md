# F6 / F9 feedback checkpoint

- Added shared `ui/MasteryDelta.tsx`: numeric changes require valid values from a named server model and no uncertainty reason. Chapter changes also require coverage and confidence; direction, concept coverage, confidence, source, and available observation time are exposed accessibly. Missing/uncalibrated estimates show the provided learning-oriented fallback.
- The concept-practice API serializes the user mutation and returns actual concept-only before/after values. First observations, changed model versions, and idempotent retries suppress delta values. Concept deltas are never presented as whole-chapter mastery.
- ConceptDetail replaces the success toast about evidence/attribution with a persistent result/change/next panel. It labels self-rated practice honestly and keeps the result after removing consumed Coach query parameters. The next action opens review.
- Chapter quiz results use the shared display and preserve an explicit more-practice fallback. Formal chapter review shows recall performance and the actual next date; its response has no verified mastery delta, so none is fabricated.
- Review filters have unambiguous time/type labels. Ordinary concept practice/override copy uses learning language; technical source details remain in the basis panel.

Validation:

- 15 backend learner-model API / recommendation tests passed against temporary SQLite, including first-observation suppression, actual concept delta, replay suppression, and ownership/idempotency regressions.
- Frontend typecheck passed. Shared mastery component (3), concept result persistence (1), and chapter quiz UI (4) checks passed with one worker.
- No deployment or paid-model calls.

Integration: i18n owner is translating new labels; root owns the remaining Today/Progress/Plan main-page copy while their broader modules are being integrated. D5 chapter estimates remain null when calibration is unavailable.
