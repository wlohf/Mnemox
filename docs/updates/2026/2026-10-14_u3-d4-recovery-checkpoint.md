# U3 D4 - independent deletion journal and age-enforced backup retention

2026-10-14, third isolated U3 implementation step.

- account_deletion_journal.py provides a private append-only JSONL journal with
  fsync of both file and directory and shared/exclusive POSIX file locks.
  User identity is user_id plus created_at, not user_id alone.
- Interrupted or malformed journal records fail closed. The application
  startup guard refuses to serve accounts from an obsolete SQL restore until
  deletion records are replayed. This guard does not delete user data itself.
- The existing backup rotation was augmented with a separate
  scripts/prune_backups.sh: enforces 14 calendar days by the creation timestamp
  encoded at dump creation time, ALSO maintains the count limit. It cleans
  expired partial/incomplete bundles; leaves other files alone. A separate
  systemd timer is documented and will only be enabled after deployment approval.
- SQLite unit tests cover stable intent identities, stage durability, invalid
  paths, a corrupt log and restored user replay guard. Shell/pytest tests
  cover stale backups even when mtime was refreshed or dumps stopped.
- This commit is D4 infrastructure only. It does not enable a destructive
  endpoint, act on /var/backups/mnemox, restore a production DB or install timers.
- Next: deletion executor with external projections, SQL and file cleanup,
  admin CLI replay and end-to-end fault-injection tests.
