# OperationalStore reconstruction contract (v1)

**Status:** evidence-based reconstruction contract for the reachable `0.13.0-rebuild` branch. This is not recovered historical source and does not claim to reproduce the unavailable `v0.5.1` implementation.

## Why this document exists

The current `construct_intelligence/api.py` imports `OperationalStore` from `construct_intelligence.operational_store` and instantiates it with:

- database path: `CI_OPERATIONAL_DB` (default `construct_intelligence_operational.sqlite3`);
- encryption key map: `CONSTRUCT_MFA_KEYRING` (JSON object of URL-safe base64 values);
- active key ID: `CONSTRUCT_MFA_ACTIVE_KEY_ID` (default `primary`).

That module is absent from the reachable `main` tree/history. The API therefore cannot import successfully as currently checked out. The API call sites below are evidence of the required public method surface; they do **not** reveal the original SQL schema or migration history.

## Public method surface observed in API call sites

### Identity, sessions and MFA

- `create_owner_and_organization(name, owner_email, owner_password)`
- `login(email, password, client_ip)`
- `verify_mfa_challenge(challenge_token, code)`
- `begin_mfa_enrollment(token)`
- `confirm_mfa_enrollment(token, code)`
- `list_sessions(token)`
- `revoke_session(token, session_id)`
- `reset_mfa_with_recovery(token, password, recovery_code)`
- `change_password(token, current_password, new_password)`
- `logout(token)`
- `logout_other_sessions(token)`

### Organization membership and authorization

- `add_member(organization_id, email, password, role)`
- `authorize(token, organization_id, roles=())`
- `authorize_project(token, project_id, roles=())`

Authorization return values are consumed as membership dictionaries. At minimum, callers use `user_id` and `organization_id`.

### Projects, cost ledger and portfolio summaries

- `create_project(organization_id, code, name, currency, approved_budget)`
- `add_cost_entry(project_id, entry_type, amount, reference, occurred_on)`
- `project_summary(project_id)`
- `portfolio_summary(organization_id)`

### Schedule and audit

- `create_milestone(project_id, name, weight_pct, planned_date)`
- `complete_milestone(project_id, milestone_id, actual_date)`
- `schedule_summary(project_id, as_of)`
- `portfolio_schedule_summary(organization_id, as_of)`
- `audit_history(project_id)`

### Controlled CSV import

- `create_import_batch(organization_id, user_id, rows, digest)`
- `import_batch(organization_id, batch_id)`
- `approve_import_batch(organization_id, batch_id, approver_user_id)`

The API explicitly treats upload as preview/approval workflow: import rows are not posted to the cost ledger until an authorized approver approves the batch.

## Required invariants from the reachable product documentation and API

These are release requirements, not assumptions about the missing schema:

1. **Tenant isolation:** every organization/project/import/audit lookup and mutation must be scoped to the authorized tenant. Cross-tenant identifiers must not disclose records.
2. **Role enforcement:** the API supplies role allow-lists to authorization calls. The store must enforce them consistently and fail closed.
3. **Password handling:** never store plaintext passwords. The product README documents salted PBKDF2-HMAC-SHA256 password hashes.
4. **Session handling:** bearer sessions are opaque, expiring and revocable. Logout and password/security changes must invalidate the intended sessions.
5. **MFA:** login with MFA enabled must return a short-lived challenge and must not issue a bearer session until verification. TOTP replay prevention, throttling, hashed one-time recovery codes and encryption-key rotation behavior must be preserved.
6. **Money representation:** the README documents integer minor-unit storage. Validate currency and precision before persistence; do not use binary floating point for monetary values.
7. **Audit integrity:** operational audit events are append-only. Do not provide update/delete paths for audit history.
8. **Import safety:** digest-based duplicate detection, preview persistence, tenant/project/currency/budget reconciliation, role-gated approval, atomic ledger posting and audit traceability are documented requirements.
9. **Schedule integrity:** milestone weights must be positive and the schedule summary must withhold progress metrics until the total planned weight is exactly 100%. Completion is recorded once and audited.
10. **Transaction boundaries:** organization + owner creation and import approval/ledger posting must be atomic. Multi-step security changes must not leave partially updated credentials, MFA state or sessions.
11. **MFA key configuration:** reject malformed keyring configuration at startup; never log key material. Encryption must use authenticated encryption and key IDs must remain associated with encrypted values.
12. **SQLite lifecycle:** use bounded busy timeouts, explicit transactions and safe connection ownership. Restore/maintenance operations must not replace a database while application connections or WAL/SHM state are active.

## Missing verification assets

The reachable repository is also missing these files recorded during source inspection:

- `tests/test_api.py`
- `tests/test_operational_store.py`
- `web/app.js`
- `web/index.html`

The README describes a bilingual dashboard, but the currently reachable API route inventory contains 33 routes and no root/static dashboard route. Reconcile that documentation/UI discrepancy before claiming the web application is restored.

## Safe reconstruction sequence

1. Recover the original `operational_store.py`, migrations and tests if an authentic source copy becomes available. Prefer that over reimplementation.
2. If authentic source is unavailable, treat any replacement as a new implementation for `0.13.0-rebuild`, not a historical recovery. First write and review a schema/migration design.
3. Implement store methods in small domains: identity/session, MFA, organization/project authorization, ledger/import, schedule/audit.
4. Add tenant-isolation tests for every read/write path, role matrix tests, MFA replay/revocation tests, money precision tests, import atomicity tests and schedule-weight tests.
5. Add API tests for all 33 routes and verify OpenAPI schemas and error mappings.
6. Restore or deliberately redesign the web dashboard; do not create placeholder UI files and call the product complete.
7. Integrate SQLite backup/restore only after connection ownership and shutdown/startup lifecycle are explicit. The separate SQLite recovery candidate PR remains intentionally isolated until this review is complete.

## Acceptance gate

Do not mark the application complete or merge a reconstructed store until:

- the API imports and starts from a clean environment;
- migrations create a new database and upgrade a prior supported database;
- all API/store tests pass;
- tenant isolation and authorization negative tests pass;
- MFA/session lifecycle tests pass;
- ledger, import approval, schedule and audit invariants pass;
- the dashboard's documented workflows are exercised end to end;
- backup/restore is tested against the actual store lifecycle.

## Evidence boundary

This contract was derived from the reachable `README.md`, `construct_intelligence/api.py`, and `construct_intelligence/baselines.py` on `main`. Where the missing implementation's behavior or schema is not visible at those call sites, this document intentionally records a requirement or an unresolved design item rather than inventing a historical fact.
