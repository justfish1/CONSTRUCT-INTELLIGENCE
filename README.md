# CONSTRUCT INTELLIGENCE — Cost & Schedule Core (0.13.0-rebuild)

A clean, independently testable reconstruction of the calculation/API layer from the documented product direction. This is **not** the missing historical v0.5.1 application source and is not represented as an integrated production application.

## Included
- Bilingual Arabic/English responsive web dashboard served by the FastAPI application; organization signup/login, portfolio view, project creation, project cost/commitment entry and project summary.
- Decimal-safe cost arithmetic and explicit budget variance.
- Earned Value metrics: CV, SV, CPI and SPI; zero denominators return `null`.
- Weighted milestone progress, overdue open weight, and late-completion flags.
- Tenant-scoped operational schedule milestones with planned/actual dates, milestone weights, one-time completion recording, audit events and bilingual dashboard workflow.
- Schedule summary with planned vs earned weighted progress and EVM PV/EV/SPI/CPI; metrics are withheld until milestone weights total exactly 100%. Earned value is explicitly based on approved budget distributed by milestone weights.
- Portfolio aggregation grouped by currency; currencies are never summed together.
- FastAPI calculation endpoints with strict request schemas.
- Controlled CSV import with explicit mapping, UTF-8 BOM handling, strict two-decimal monetary precision, row/size limits, finite/non-negative validation, saved preview batches, SHA-256 duplicate-file detection, tenant/project/currency/budget reconciliation, role-gated approval, atomic ledger posting and audit traceability.
- CSV export with quoting and spreadsheet formula-injection mitigation.
- SQLite append-only project baseline revisions with SHA-256 integrity hashes and database triggers blocking update/delete.
- Operational organizations, projects, actual/commitment cost entries and append-only audit events; monetary values are stored in integer minor units.
- Authentication with salted PBKDF2-HMAC-SHA256 password hashes, opaque bearer sessions, expiry and logout revocation.
- Optional TOTP multi-factor authentication with enrollment confirmation, one-time recovery codes stored as hashes, five-attempt user-level throttling and TOTP replay prevention.
- MFA challenge flow in both API and bilingual dashboard; login does not issue a bearer session until the second factor is verified.
- Organization membership and role-based access control; project operations are tenant-scoped.

## Authentication flow
1. `POST /v1/organizations` with `name`, `owner_email`, and `owner_password` creates an organization and its first owner atomically. Password length: 12–256 characters.
2. `POST /v1/auth/login` with `email` and `password` returns a bearer token and organization memberships when MFA is not enabled. If MFA is enabled, it returns a short-lived challenge and no bearer token.
3. `POST /v1/auth/mfa/enroll` (authenticated) creates a pending TOTP secret and `otpauth://` URI. Add the secret to an authenticator app.
4. `POST /v1/auth/mfa/confirm` (authenticated) confirms a six-digit TOTP code, enables MFA and returns ten one-time recovery codes. Store these codes securely; they are shown only once.
5. Complete MFA login with `POST /v1/auth/mfa/challenge` using `challenge_token` and a TOTP or unused recovery code. Challenges expire after five minutes; failed verification is throttled per user.
6. Send `Authorization: Bearer <access_token>` for protected organization/project endpoints. Tokens expire after 12 hours.
7. `POST /v1/auth/logout` revokes the current session; `POST /v1/auth/logout-other-sessions` revokes other sessions while preserving the current one.
8. `POST /v1/organizations/{organization_id}/members` allows owner/admin to provision `admin`, `project_manager`, `analyst`, or `viewer` accounts with an initial password.

Role rules: owner/admin/project_manager can create projects and write cost entries; owner/admin can provision members; all organization members can read project summaries and audit history. Cross-tenant project access is rejected.

## Controlled CSV cost import
The organization import workflow accepts one row per existing project. The `project_id` value must be the internal project UUID (not the human-readable project code). The approved budget and currency in the file must exactly reconcile to the existing project record before approval. Monetary values support at most two decimal places. A file is saved as a pending batch; no ledger writes occur until an owner/admin/project manager approves it. Each project may appear once per batch, the same exact file cannot be submitted twice to one organization, and approval is all-or-nothing.

Canonical CSV header example:

```csv
project_id,currency,approved_budget,actual_cost,committed_cost
<existing-project-uuid>,EGP,1000000.00,125000.50,300000.00
```

The dashboard supports explicit mapping from source headers to these five canonical fields. Use the protected organization-scoped endpoints above for operational imports; the older `/v1/import/cost-csv` endpoint remains preview-only and does not create a saved approval batch.

## Main endpoints
- `GET /` — web dashboard.
- `GET /app.js` — first-party dashboard client.
- `GET /health`
- `POST /v1/cost-position`
- `POST /v1/earned-value`
- `POST /v1/milestone-progress`
- `POST /v1/portfolio/cost-summary`
- `POST /v1/import/cost-csv` — unauthenticated calculation-core preview only; does not post ledger entries.
- `POST /v1/organizations/{organization_id}/imports/cost-csv` — protected saved preview; owner/admin/project_manager/analyst can submit.
- `GET /v1/organizations/{organization_id}/imports/{batch_id}` — protected tenant-scoped batch review.
- `POST /v1/organizations/{organization_id}/imports/{batch_id}/approve` — owner/admin/project_manager only; atomically reconciles and posts actual/commitment entries.
- `POST /v1/export/cost-csv`
- `POST /v1/organizations` — creates organization + owner.
- `POST /v1/auth/login` — password step; returns a second-factor challenge for MFA-enabled accounts.
- `POST /v1/auth/mfa/enroll` — authenticated TOTP enrollment initiation.
- `POST /v1/auth/mfa/confirm` — authenticated TOTP enrollment confirmation and one-time recovery-code generation.
- `POST /v1/auth/mfa/challenge` — complete MFA login.
- `POST /v1/auth/logout`
- `POST /v1/auth/logout-other-sessions`
- `POST /v1/organizations/{organization_id}/members`
- `GET /v1/organizations/{organization_id}/portfolio-summary` — protected; totals remain separated by currency.
- `POST /v1/organizations/{organization_id}/projects` — protected.
- `POST /v1/projects/{project_id}/cost-entries` — protected.
- `GET /v1/projects/{project_id}/operational-summary` — protected.
- `GET /v1/projects/{project_id}/audit-history` — protected.
- `POST /v1/projects/{project_id}/schedule/milestones` — protected; adds a weighted schedule milestone.
- `POST /v1/projects/{project_id}/schedule/milestones/{milestone_id}/complete` — protected; records completion once.
- `GET /v1/projects/{project_id}/schedule-summary?as_of=YYYY-MM-DD` — protected; reports planned/earned progress and EVM metrics when weights total 100%.
- `POST /v1/projects/{project_id}/baselines` — protected, organization-scoped revision creation.
- `GET /v1/projects/{project_id}/baselines` — protected, organization-scoped revision history. Existing pre-migration baseline rows are preserved but have no organization assignment and are not exposed through tenant APIs.

## Web dashboard
Open `http://127.0.0.1:8000/` after starting the API. The browser keeps the short-lived bearer token in `sessionStorage` for the current tab only. No third-party scripts are loaded. API responses use no-store caching, and the app sets a restrictive CSP and baseline browser security headers. HSTS is set only when served over HTTPS. The CSV import panel reads the header row, allows explicit mapping of the five canonical fields, previews uploaded rows and displays the approval action; server-side role checks remain authoritative.

## Install and run
Python 3.10+.

```bash
python -m pip install -e '.[api,test]'
uvicorn construct_intelligence.api:app --reload
```

API docs: `/docs`.

Set `CI_BASELINE_DB` and `CI_OPERATIONAL_DB` to configure database paths. Operational schema migrations are versioned through migration 11; production migration orchestration and backup/restore procedures still need to be established.

## Tests
```bash
python -m unittest discover -s tests -v
```

## Production warning
This remains a prototype. Do not expose it publicly without upstream/WAF rate limiting, MFA/account recovery, trusted-proxy configuration, production migration and backup/restore strategy, HTTPS/reverse-proxy hardening, independent security review, and production database validation. Application-level login throttling is included, but is not a complete edge protection layer. No ERP/Primavera/BIM writes or verified EAC forecasting are implemented. The `forecast_at_completion_proxy` is actual cost plus remaining commitments only, not a true EAC forecast.

### Portfolio schedule intelligence (0.8.0)
Authenticated endpoint: `GET /v1/organizations/{organization_id}/portfolio-schedule-summary?as_of=YYYY-MM-DD`.
It reports schedule completeness per project and aggregates PV, EV and AC only within each currency, deriving SPI and CPI without cross-currency conversion. Incomplete schedules remain visible but are excluded from ratios. The dashboard exposes the same report in Arabic and English. Milestone-weighted EV remains a planning proxy, not verified physical progress.

Session control: `POST /v1/auth/logout-other-sessions` revokes all other active sessions for the authenticated user while keeping the current bearer session active.


### Login throttling (0.9.0)
The login endpoint records failed attempts in the operational SQLite database using a SHA-256 key derived from normalized email and client address. Five failures within a 15-minute window trigger a 15-minute lock and HTTP 429 with `Retry-After: 900`. A successful login clears the corresponding throttle record. Correct trusted-proxy configuration and upstream rate limiting are still required in deployment.

## MFA security notes (0.10.0)
- TOTP uses 30-second time steps, six digits and SHA-1 as required by common authenticator-app interoperability. A small clock-skew window is accepted; each accepted TOTP time step can be used only once.
- Recovery codes are generated once, stored as SHA-256 hashes and consumed atomically. MFA challenge failures are rate-limited across newly issued challenges (five failures per user in a 15-minute window).
- The current prototype stores the TOTP shared secret in the local SQLite database. Encrypt secrets at rest with a managed key service before production deployment; enforce HTTPS, protect backups and conduct an independent security review. Password reset/account recovery delivery and self-service MFA reset are not yet implemented.


## Session controls and password changes (0.11.0)

- `GET /v1/auth/sessions` lists active sessions for the authenticated user; only an opaque session identifier, timestamps and a current-session flag are returned. Raw bearer tokens and token hashes are never returned.
- `DELETE /v1/auth/sessions/{session_id}` revokes another session belonging to the same user. The current session cannot be revoked through this endpoint.
- `POST /v1/auth/change-password` requires the current password and a new password of 12–256 characters. A successful change revokes every other session while preserving the current session.
- Schema migration 11 adds opaque session identifiers and backfills existing sessions.
- Password reset by email is not included: no verified email-delivery provider or secure delivery configuration is present in this rebuild.


## MFA recovery (0.12.0)

An authenticated user can disable MFA only by presenting the current account password and an unused one-time recovery code. The code is consumed, MFA challenges/throttles are cleared, and other active sessions are revoked in one transaction; the current session is retained for re-enrollment. This is not an email password-reset flow. TOTP secrets remain unencrypted in this SQLite prototype and must be protected by managed encryption before production.


## MFA secret encryption (0.13.0)

MFA TOTP seeds are encrypted at rest with AES-256-GCM. Configure a keyring before enabling MFA:

- `CONSTRUCT_MFA_KEYRING`: JSON object mapping key IDs to base64url-encoded 32-byte keys.
- `CONSTRUCT_MFA_ACTIVE_KEY_ID`: key ID used for new secrets and key rotation (defaults to `primary`).
- Keep previous key IDs in the keyring until all secrets encrypted with them have been rotated.
- Store the keyring in a managed secret store; never commit it to source control or place it in the application database.

Generate a key with `python -c "import secrets,base64; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip('='))"`.

`OperationalStore.rotate_mfa_encryption_keys()` re-encrypts stored MFA seeds using the active key. Deploy the new key alongside the old key, run the rotation, verify the returned count, then retain the old key until backup retention and rollback windows expire. Legacy plaintext MFA seeds are upgraded on their first successful read; ensure a valid keyring is configured before users authenticate with MFA.
