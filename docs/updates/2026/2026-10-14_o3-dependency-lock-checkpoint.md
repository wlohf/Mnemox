# 2026-10-14 | O3 backend dependency hash-lock implementation

Scope: reproducible Python dependency installation, without deployment.

- Production requirements.lock: 158 fully pinned distributions and SHA256 download hashes.
- Developer requirements-dev.lock: 164 pinned distributions (includes local SMTP test backend), with the same exact versions as production for all shared packages.
- Generated using uv 0.13.0 from requirements.txt / requirements-dev.txt, targeting Python 3.11 Linux, with hashes.
- Python 3.11 inside disposable python:3.11-slim container: pip --dry-run --require-hashes on production lock passed.
- Python 3.12 local venv: pip --dry-run --require-hashes on both production and dev lock passed.
- Dockerfile now uses pip --require-hashes against production lock. Two disposable builds succeeded and pip freeze output matched exactly. Image smoke test: pip check clean and FastAPI app import succeeded.
- GitHub CI two Python 3.11 backend jobs install from requirements-dev.lock with hash verification; audit uses production lock.
- README and CONTRIBUTING explain supported Python 3.11 / 3.12 and regenerate/test/commit flow.
- Locked dependency versions do include some third-party upgrades compared with current local venv. Full backend suite against the image remains a formal Step 7 requirement. No live service containers were changed.
- O8 non-root Docker user and named-volume permissions addressed in a separate next commit.
