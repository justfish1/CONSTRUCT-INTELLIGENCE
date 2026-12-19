# Changelog

## 0.4.0-rebuild — 2026-12-19
- Added organization owner bootstrap with validated email and password policy.
- Added PBKDF2-HMAC-SHA256 password hashing with per-user random salts.
- Added persistent opaque bearer sessions, 12-hour expiry and logout revocation; only token hashes are stored.
- Added organization memberships and role checks for owner, admin, project_manager, analyst and viewer.
- Added member provisioning for owner/admin with constrained assignable roles.
- Enforced organization membership before project reads, cost writes and audit-history reads.
- Returned not-found for cross-tenant project access to reduce resource enumeration.
- Added organization-scoped baseline revisions; migrated existing baseline tables by adding organization ownership while preserving legacy rows as unassigned and inaccessible through tenant APIs. Re-enabled authenticated baseline endpoints.
- Added schema migration v2 for users, memberships and sessions.
- Added an authenticated organization portfolio summary endpoint, aggregating actual/committed/budget positions without mixing currencies.
- Added API tests for authentication, logout, viewer write denial and cross-tenant read/write isolation.

## 0.3.0-rebuild
- Added operational SQLite organizations, projects, cost entries and append-only audit events.
- Added operational API endpoints and tests.

## 0.2.0-rebuild
- Added baseline revisioning, CSV preview/import and safe CSV export.

## 0.1.0-rebuild
- Added core cost, earned-value, milestone and portfolio calculations.

## 0.5.0-rebuild — 2026-12-19
- Added responsive Arabic/English portfolio dashboard served from FastAPI.
- Added organization signup and login UI, portfolio currency-separated metrics, project creation, project details, and actual/commitment cost entry UI.
- Kept bearer tokens in sessionStorage; dashboard uses same-origin API calls and no third-party scripts.
- Added static dashboard delivery tests.


## 0.6.0-rebuild — 2026-12-19
- Added schema migration v3 and tenant-scoped project schedule milestones with positive percentage weights, planned dates and one-time actual completion dates.
- Added schedule APIs to create milestones, record completion and retrieve schedule summaries; all writes require owner/admin/project_manager and project membership.
- Enforced milestone weight ceiling at 100%; schedule and EVM metrics remain withheld until configured weights total exactly 100%.
- Added planned vs earned weighted progress, overdue/open and late completion indicators, and EVM PV/EV/SPI/CPI using approved project budget distributed by milestone weights.
- Added immutable completion semantics and audit events for milestone creation/completion.
- Added bilingual dashboard controls to add milestones, review progress and record completion.
- Added API tests for schedule lifecycle, incomplete schedules, weight limits, tenant isolation, viewer restrictions and completion immutability.


## 0.7.0-rebuild — 2026-12-19
- Added operational schema migrations v4-v6 for tenant-scoped import batches, immutable batch retention, source-file SHA-256 uniqueness per organization and approver identity tracking.
- Added authenticated CSV import preview batches, batch retrieval and role-gated approval endpoints.
- Added strict project ID uniqueness per batch, project ownership, currency and approved-budget reconciliation before approval.
- Added atomic posting of actual-cost and commitment entries; any validation failure rolls back all ledger writes.
- Added import preview/approval/apply audit events, creator and approver identity tracking, and source references on generated ledger entries.
- Added a database-level approval guard: import batch contents are immutable and a batch can transition only once from pending to approved; batch deletion is blocked.
- Added duplicate submission prevention, approval replay prevention, cross-tenant isolation and viewer approval denial.
- Added browser CSV upload, preview table, approval action and bilingual interface copy.
- Added UTF-8 BOM support and rejection of monetary values with more than two decimal places to avoid silent rounding on import.
- Added baseline security headers (CSP, frame denial, MIME sniffing protection, referrer and permissions policies) and no-store caching for API responses; HSTS is emitted only over HTTPS.
- Added API tests for successful posting, no-write-before-approval, duplicate submission, role restrictions, tenant isolation, all-or-nothing rollback, currency/budget reconciliation and duplicate project rows.

## 0.8.0-rebuild — Portfolio schedule intelligence and session control
- Added authenticated tenant-scoped portfolio schedule summary by analysis date.
- Aggregates PV, EV, AC, SPI and CPI only within matching currency buckets; never combines currencies.
- Separately counts complete, incomplete-weight and unconfigured schedules; incomplete projects remain visible and are excluded from ratios.
- Includes per-project schedule status and SPI/CPI for complete schedules, with an explicit limitation that milestone-weighted EV is a planning proxy rather than verified physical progress.
- Added bilingual portfolio schedule health panel to the dashboard, including analysis date, currency-level indices and per-project status.
- Added authenticated logout-other-sessions endpoint that revokes a user's other active sessions while preserving the current session.
- Validation: 69 automated tests pass; Python compilation and JavaScript syntax checks pass.


## 0.9.0-rebuild
- Added persistent SQLite-backed login throttling keyed by a SHA-256 digest of normalized email and client IP: five failed attempts within 15 minutes trigger a 15-minute lock; successful login clears the matching counter.
- Login throttling returns HTTP 429 with `Retry-After: 900`; ordinary invalid credentials remain a generic HTTP 401.
- Added schema migration 7 and regression tests for lockout, client-key isolation, and successful-login reset.
- This is an application-level control, not a substitute for edge/WAF rate limiting, proxy-aware trusted-client-IP configuration, MFA, or an independent security review.


## 0.9.0-rebuild — Persistent login throttling
- Added SQLite-backed login attempt throttling keyed by a SHA-256 digest of normalized email and client address.
- Five failed password attempts within 15 minutes trigger a 15-minute lock; HTTP 429 includes `Retry-After: 900`.
- Added schema migration v7 and upgrade coverage.

## 0.10.0-rebuild — Multi-factor authentication and session hardening
- Added TOTP MFA enrollment and confirmation with 30-second, six-digit authenticator codes.
- Password login for MFA-enabled users now issues a five-minute challenge and does not issue a bearer session until second-factor verification succeeds.
- Added ten one-time recovery codes per enrollment; only SHA-256 hashes are stored and each code is consumed once.
- Added user-wide MFA verification throttling across newly issued challenges and TOTP time-step replay prevention.
- Added schema migrations v8-v10, including recovery-code/challenge storage, MFA throttles and last accepted TOTP step.
- Added bilingual dashboard MFA enrollment and login challenge flows.
- Added API/store tests for enrollment, challenge completion, recovery-code one-time use, replay prevention, cross-challenge throttling and legacy schema upgrades.


## 0.11.0-rebuild — session management and password change

- Added migration 11 with opaque session IDs and backfill for legacy sessions.
- Added per-user active-session listing and revocation of a user's other active sessions.
- Added current-password-verified password changes and automatic revocation of other sessions.
- Added regression tests for session isolation, revocation boundaries and schema upgrade.
- Email password reset remains deferred pending verified email delivery configuration.


## 0.12.0-rebuild — MFA recovery
- Added password + one-time recovery-code MFA reset with atomic code consumption and revocation of other sessions.
- Added regression tests for invalid proof, single-use recovery and session invalidation.
- Email password reset and managed TOTP-secret encryption remain outstanding.


## 0.13.0-rebuild
- Encrypt MFA TOTP secrets at rest using AES-256-GCM.
- Add configurable multi-key keyring and active key selection.
- Add explicit MFA secret key rotation and legacy plaintext upgrade on successful read.
- Add tests for ciphertext-at-rest, wrong-key fail-closed behavior, and key rotation.
