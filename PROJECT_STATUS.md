# CONSTRUCT INTELLIGENCE — Project Status

**Current rebuild artifact:** `0.13.0-rebuild`  
**Status date:** 2026-12-19  
**Scope:** Egypt-first construction portfolio intelligence prototype; not a replacement for ERP, Primavera or BIM.

## Verified in 0.7.0
- Controlled CSV import workflow is implemented end-to-end: tenant-scoped saved preview batches, SHA-256 duplicate-file prevention, review endpoint, role-gated approval and atomic posting to actual/commitment ledgers.
- Approval reconciles every project ID to the requesting organization and requires currency and approved budget to match the existing project; duplicate project rows are rejected. Any failing row aborts the entire transaction. Batch records preserve creator and approver user IDs; database triggers prevent content edits, deletion or approval-state rollback.
- CSV batch preview, approval and per-project posting are audited; source batch ID is included in ledger entry references.
- Bilingual dashboard supports CSV file upload, explicit column mapping, preview and approval.
- UTF-8 BOM is supported; monetary import values beyond two decimal places are rejected instead of silently rounded.
- HTTP responses include CSP, anti-framing, no-sniff, referrer/permissions policies and no-store for API responses; HSTS is conditional on HTTPS.
- 66 automated tests pass from a clean release archive; JavaScript syntax check and live API/UI smoke checks pass.

## Verified in 0.6.0
- 55 automated unit/API/web-delivery tests pass from a cleanly extracted release archive.
- JavaScript syntax check passes; live Uvicorn smoke test returns `/health`, dashboard `/`, and `/app.js` successfully.
- Responsive Arabic/English web dashboard served by FastAPI with no third-party JavaScript dependencies.
- Organization signup/login, currency-separated portfolio metrics, project creation, project detail summaries and actual/commitment cost entry workflows.
- Bearer token is held in browser `sessionStorage` for the current tab; logout revokes the session.
- Password hashing uses PBKDF2-HMAC-SHA256 with per-user random salt; sessions are opaque, stored as token hashes and expire after 12 hours.
- Organization roles: owner, admin, project_manager, analyst, viewer. Project write operations are role-restricted; viewer cannot write.
- Cross-tenant project read/write attempts are rejected; inaccessible project IDs return 404.
- Baseline revisions are organization-scoped and append-only, with SHA-256 integrity hashes. Legacy revisions are preserved as unassigned and are not exposed through tenant APIs.
- Cost/EVM calculations, currency-separated portfolio aggregation, CSV preview/export, formula-injection mitigation and append-only audit events remain tested.
- Tenant-scoped schedule milestones support weighted progress, planned/actual dates, one-time completion, audit events and bilingual dashboard controls.
- Schedule EVM (PV/EV/SPI/CPI) is available only when milestone weights total exactly 100%; EV is calculated as approved project budget multiplied by earned milestone weight, not from an independently validated physical-quantity model.

## Product limitations and risks
- Prototype only; not approved for public production deployment.
- No independent security review, password reset/account recovery delivery, invitation email, self-service MFA reset, managed encryption for TOTP secrets, session inventory UI, distributed rate limiting, or hardened production reverse-proxy configuration.
- SQLite is a local prototype store, not a validated multi-instance production database; no production migration framework is included.
- No live ERP/Primavera/BIM integrations; the generic CSV calculation endpoint remains preview-only, while the authenticated organization import workflow posts ledger entries only after approval.
- No customer validation or verified willingness-to-pay evidence yet.
- `forecast_at_completion_proxy` is actual cost plus remaining commitments only; it is not a true EAC forecast.
- Baseline endpoint is protected, but baseline data should receive further operational validation before production use.

## Next engineering priorities
1. Implement password reset/account recovery delivery and safe MFA reset/recovery procedures; complete independent security review.
2. Validate the CSV import/reconciliation workflow with real contractor sample files and richer mapping presets.
3. Extend schedule revisioning and add planned-vs-actual portfolio reporting at portfolio level.
4. Introduce production-grade migrations and a concurrency-safe database deployment path.
5. Conduct browser-level UI automation and independent security review.
6. Validate data mapping, KPIs and workflows with Egyptian contractors using anonymized real project data.

## Commercial validation boundary
The initial target remains mid-sized and large general contractors in Egypt. The product is an integration-first portfolio intelligence layer over existing ERP/Primavera/BIM tools. Market size, customer demand, differentiation and pricing remain hypotheses until validated through customer interviews and pilots.

## Verified in 0.8.0
- Tenant-scoped portfolio schedule health endpoint accepts an analysis date and reports each project's schedule state.
- Portfolio PV/EV/AC, SPI and CPI aggregate only inside each currency bucket; no FX conversion or cross-currency total is performed.
- Incomplete or unconfigured schedules remain visible and are excluded from aggregate ratios, with separate status counts.
- Dashboard adds bilingual portfolio schedule analysis with date selection, currency-level SPI/CPI and per-project schedule status.
- Users can revoke their other active sessions while preserving the session used for the revocation request.
- 69 automated tests pass; Python compilation and JavaScript syntax checks pass.


## 0.9.0 rebuild work
Persistent login throttling is now implemented in SQLite. It counts failed attempts per normalized email + client address (stored only as a SHA-256 key), locks after five failures in a 15-minute window, and clears the key after successful authentication. HTTP 429 includes `Retry-After: 900`. This control depends on correct trusted proxy/client-IP configuration and does not replace upstream rate limiting. MFA, password recovery, production-grade database migration operations, and independent security testing remain outstanding.


Release checkpoint: **0.9.0-rebuild candidate**. The new persistent login throttle is covered by API and store tests, including an upgrade test from schema version 6 to 7. The test suite currently contains 72 tests. Remaining high-priority gaps include MFA, account recovery, trusted-proxy deployment configuration, upstream/WAF throttling, database backup/restore drills, production migration operations, and independent security review. The product remains a pilot candidate, not certified production software.


## 0.10.0 rebuild work — MFA and authentication hardening
- Added TOTP MFA enrollment and confirmation endpoints plus bilingual dashboard setup. The dashboard displays a manual setup secret and one-time recovery codes; users must store recovery codes securely.
- MFA-enabled password login returns a five-minute challenge, never an access token, until a valid TOTP or unused recovery code is supplied.
- TOTP is six-digit/30-second with a limited clock-skew window; accepted time steps cannot be replayed.
- Recovery codes are ten randomly generated one-time values; SHA-256 hashes are stored and codes are atomically consumed.
- MFA failures are throttled per user across distinct challenges after five failures in a 15-minute window.
- Added SQLite migrations v8-v10 for MFA credentials, challenge state, recovery codes, throttles and TOTP replay tracking.
- Dashboard now handles MFA login challenges and authenticated enrollment.
- Full test suite contains 78 tests and passes from both the working tree and a freshly extracted release archive. Python compilation and JavaScript syntax checks pass.
- Live Uvicorn smoke checks from the clean archive return `/health` with version `0.10.0-rebuild`, dashboard `/` = 200 and `/app.js` = 200; MFA markup and client logic are present.
- Release archive integrity passes; runtime SQLite databases and Python cache artifacts are excluded.

## 0.10.0 security boundary
The TOTP shared secret is currently stored in the prototype SQLite database without application-level encryption. Before production, move secret protection to managed encryption/key storage, enforce HTTPS, secure database backups, validate proxy/client-IP trust, implement password reset and MFA reset procedures, and obtain an independent security review. This release remains a controlled pilot build, not production-certified software.

Release checkpoint: **0.10.0-rebuild verified package** (superseded by 0.11.0).

The exact archive size and SHA-256 are recorded in the release handoff accompanying the package.


## 0.11.0 rebuild work — session controls and password change

- Added opaque per-session identifiers with migration 11 and backfill for existing sessions.
- Added authenticated session listing and user-scoped revocation of a selected other session. Current-session revocation remains the explicit logout operation.
- Added password change requiring the current password; successful changes revoke all other active sessions while preserving the caller's session.
- Added API and operational-store tests for session isolation, self-revocation prevention, password verification, session revocation and migration.
- Email-based password reset is intentionally not implemented because no verified mail delivery service/configuration is available.
- These are application-level controls, not an independent security audit or production readiness claim.


## 0.12.0 rebuild work — MFA recovery
- Added authenticated MFA reset requiring the current password plus an unused recovery code.
- Recovery-code consumption, MFA state removal, challenge/throttle cleanup and revocation of other sessions are atomic; current session remains active for re-enrollment.
- Added operational-store and API regression tests.
- Email-based password reset is still not implemented; no verified email delivery configuration is present. TOTP secret encryption/key management and independent security review remain production blockers.


## Release checkpoint 0.13.0-rebuild

Added AES-256-GCM encryption at rest for MFA TOTP secrets, key-ID-tagged ciphertext envelopes, configurable keyring and active key ID, explicit re-encryption for key rotation, and lazy upgrade of legacy plaintext seeds on successful read. Requires external managed secret storage for the keyring. Key rotation must retain old keys until all records and backups are migrated. This is not a substitute for a managed KMS/HSM or an independent security review.
