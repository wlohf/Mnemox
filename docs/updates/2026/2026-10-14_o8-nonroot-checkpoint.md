# 2026-10-14 | O8 non-root backend checkpoint

Implemented in Docker source; deployment and touching existing production volumes were not performed.

- Backend image now creates app user/group 10001:10001 and runs migration command and Uvicorn via USER app.
- Docker Compose includes a one-off backend-volume-init service (Alpine root, no networking or application secrets) to migrate ownership of the three existing Compose data volumes: runtime_data, uploads, chromadb. Backend depends on its successful completion. PostgreSQL volume remains untouched.
- scripts/rehearse_backend_nonroot.sh uses three uniquely named disposable volumes and removes them after testing. It runs an initializer equivalent to Compose and starts the actual image with data, uploads and Chroma mounted, checking non-root UID/GID 10001.
- Successful smoke: uploaded document write, user image write, data-export ZIP write, SQLite migrations to revision 20261014_52, Chroma persistent collection insertion/read. Original production volumes were neither mounted nor modified.
- Full Docker image with hashed Python requirements built before the rehearsal, Compose configuration validated.
- Deferred release gate: run test on approved staging clone with real data-volume structure and exercise HTTP endpoints; obtain permission before applying one-off root ownership migration to existing live volume. Do NOT run the init service against production outside an approved maintenance window.
- Frontend nginx non-root conversion is optional and not included in this backend hardening milestone.
