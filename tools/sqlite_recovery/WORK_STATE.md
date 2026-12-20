# SQLite Recovery Patch — repository handoff

- Baseline documented by main README: 0.13.0-rebuild.
- Candidate code is isolated under `tools/sqlite_recovery/`; it is not integrated with FastAPI.
- Tests run locally on 2026-12-20: 18/18 passed; Python compilation passed; CLI help passed; end-to-end CLI backup/verify/restore/prune smoke passed.
- V3 standalone archive SHA-256: `61909a6b76ecdcd95e8c169683d4d374b09467fedd84b5f0f21d286a305ee05b`.
- Source blocker remains: the repository API imports `construct_intelligence.operational_store.OperationalStore`, but that module is absent from the reachable tree/history; the dashboard assets and API/store test files are also missing.
- Do not merge as a production feature until the original OperationalStore implementation and full application source are restored, then integrate and run the complete suite.
