# 2026-10-14 | Stage 6.4 O4-O7 implementation checkpoint

Status: implemented in source, tested with isolated databases/jsdom, not deployed.

- O4: apiFetch supports authRedirect=false; /api/auth/me probes do not show spurious session expired or reload login. Public /login, /privacy, /reset-password and /verify-email routes do not redirect on incidental 401. Authenticated requests still surface real expirations.
- O5: SyncEngine periodic timer changed from 30 seconds to five minutes only while tab is visible. Visibility restoration, focus and network recovery trigger immediate sync. Committed local Dexie write intents request immediate sync; CAS, generation and logout safeguards remain.
- O6: GET /api/materials uses SQLAlchemy defer(Material.content) and keeps list response content null without fetching megabyte-sized text. Detail and reading routes retain full-text access.
- O7: GET /api/uploads authenticates before checking path existence. Invalid/missing token gets 401; authenticated 404 behavior remains.
- Verification: frontend all 72 files, 474 tests, TypeScript, ESLint, i18n audit, production build passed. Backend targeted security/upload/material projection 47 tests passed. No live deployment.
- Remaining 6.4: O3 Python hashed dependency lock and O8 nonroot Docker user with writable volume rehearsal. Formal browser and entire backend suite deferred to Step 7.
