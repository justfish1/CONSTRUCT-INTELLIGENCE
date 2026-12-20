# SQLite Recovery Patch Candidate — CONSTRUCT INTELLIGENCE

**Status:** standalone candidate for the 0.13.0-rebuild baseline. It is not wired to FastAPI or the application's connection lifecycle.

## Capabilities
- Consistent online SQLite backup through SQLite's Backup API.
- SHA-256 manifest, integrity verification, and trusted-hash verification.
- Staged restore with integrity/hash verification and atomic replacement.
- Restore refuses while target `-wal` or `-shm` sidecars exist.
- Retention removes only verified backup/manifest pairs; unknown files are preserved.
- CLI: `backup`, `verify`, `restore`, and `prune`.

## Run
From this directory:

```bash
export CI_OPERATIONAL_DB=/var/lib/construct-intelligence/operational.db
export CI_BACKUP_DIR=/var/backups/construct-intelligence
python backup_cli.py backup
python backup_cli.py verify /var/backups/construct-intelligence/operational-YYYYMMDDTHHMMSSZ.db
python backup_cli.py prune --keep 14 --older-than-days 30
```

Restore requires a trusted SHA-256 value and a stopped application:

```bash
python backup_cli.py restore /path/to/backup.db --sha256 <trusted-sha256>
```

Run tests with `python -m unittest discover -s tests -v`.

## Required before integration/release
1. Inspect the actual `OperationalStore` connection ownership and migration behavior.
2. Wire backup to a safe database lifecycle boundary; do not restore with open connections.
3. Add owner/admin-only authenticated operations and append-only audit events.
4. Add encrypted off-host storage, scheduled execution, alerting, restore drills, and production migration validation.

This patch does not provide encryption, cloud replication, scheduling, authenticated API endpoints, or production orchestration.
