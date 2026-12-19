# CONSTRUCT INTELLIGENCE — Cost & Schedule Core (0.13.0-rebuild)

A clean, independently testable reconstruction of the calculation/API layer from the documented product direction. This is **not** the missing historical v0.5.1 application source and is not represented as an integrated production application.

## Included
- Bilingual Arabic/English responsive web dashboard served by FastAPI; organization signup/login, portfolio view, project creation, cost/commitment entry and project summary.
- Decimal-safe cost arithmetic, budget variance, earned-value CV/SV/CPI/SPI, weighted milestone progress and late/overdue indicators.
- Tenant-scoped schedule milestones, audit events and schedule EVM metrics withheld until weights total exactly 100%; EV is a budget-weighted planning proxy.
- Currency-separated portfolio aggregation; currencies are never summed together.
- Controlled CSV preview/import with explicit mapping, UTF-8 BOM, precision and size limits, duplicate detection, tenant/project/currency/budget reconciliation, role-gated approval, atomic ledger posting and audit traceability.
- CSV export with spreadsheet formula-injection mitigation; append-only SQLite baselines with SHA-256 integrity hashes.
- Tenant-scoped organizations, projects, cost entries and audit events; monetary values stored in integer minor units.
- PBKDF2-HMAC-SHA256 password hashes, opaque bearer sessions, expiry, logout, roles and tenant isolation.
- Optional TOTP MFA, one-time hashed recovery codes, user-level throttling, replay prevention and encrypted TOTP secrets using AES-256-GCM with configurable keyring and rotation.

## Authentication flow
1. `POST /v1/organizations` creates an organization and owner; password length is 12–256 characters.
2. `POST /v1/auth/login` returns a bearer token unless MFA is enabled, in which case it returns a short-lived challenge only.
3. Authenticated `POST /v1/auth/mfa/enroll` starts TOTP enrollment; `POST /v1/auth/mfa/confirm` confirms it and returns ten one-time recovery codes.
4. `POST /v1/auth/mfa/challenge` completes MFA login with a TOTP or unused recovery code.
5. Send `Authorization: Bearer <access_token>` to protected endpoints; tokens expire after 12 hours.
6. `POST /v1/auth/logout` revokes the current session; `POST /v1/auth/logout-other-sessions` revokes other sessions.
7. Owner/admin can provision admin, project_manager, analyst or viewer members.

## Controlled CSV cost import
The organization import workflow accepts one row per existing project. `project_id` must be the internal project UUID. Currency and approved budget must match the existing project before approval. Monetary values support at most two decimal places. A file is saved as a pending batch; no ledger writes occur until an authorized approver approves it. Duplicate project rows and duplicate file submissions are rejected; approval is all-or-nothing.

Canonical headers: `project_id,currency,approved_budget,actual_cost,committed_cost`. The dashboard supports explicit mapping from source headers. The generic `/v1/import/cost-csv` endpoint is preview-only.

## Main endpoints
- `GET /`, `GET /app.js`, `GET /health`
- `POST /v1/cost-position`, `POST /v1/earned-value`, `POST /v1/milestone-progress`, `POST /v1/portfolio/cost-summary`
- `POST /v1/import/cost-csv` (preview only), `POST /v1/export/cost-csv`
- `POST /v1/organizations`, `POST /v1/auth/login`, `POST /v1/auth/mfa/enroll`, `POST /v1/auth/mfa/confirm`, `POST /v1/auth/mfa/challenge`, `POST /v1/auth/logout`, `POST /v1/auth/logout-other-sessions`
- Organization import preview/review/approval: `POST /v1/organizations/{organization_id}/imports/cost-csv`, `GET /v1/organizations/{organization_id}/imports/{batch_id}`, `POST /v1/organizations/{organization_id}/imports/{batch_id}/approve`
- `POST /v1/organizations/{organization_id}/members`, `GET /v1/organizations/{organization_id}/portfolio-summary`, `GET /v1/organizations/{organization_id}/portfolio-schedule-summary`
- Project operations: `POST /v1/organizations/{organization_id}/projects`, `POST /v1/projects/{project_id}/cost-entries`, `GET /v1/projects/{project_id}/operational-summary`, `GET /v1/projects/{project_id}/audit-history`
- Schedule: `POST /v1/projects/{project_id}/schedule/milestones`, `POST /v1/projects/{project_id}/schedule/milestones/{milestone_id}/complete`, `GET /v1/projects/{project_id}/schedule-summary`
- Baselines: `POST /v1/projects/{project_id}/baselines`, `GET /v1/projects/{project_id}/baselines`

## Install and run
Python 3.10+.

```bash
python -m pip install -e '.[api,test]'
uvicorn construct_intelligence.api:app --reload
```

API docs: `/docs`. Configure `CI_BASELINE_DB` and `CI_OPERATIONAL_DB` for database paths. Operational schema migrations are versioned through migration 12; production migration orchestration and backup/restore procedures remain outstanding.

## Tests
```bash
python -m unittest discover -s tests -v
```

## Production warning
This remains a prototype and is not approved for public production deployment. Before production, complete independent security review, password reset/account recovery delivery, managed KMS/HSM key custody, backup/restore drills, concurrency-safe production database deployment, trusted-proxy and upstream/WAF rate limiting, HTTPS/reverse-proxy hardening, browser automation and real contractor pilot validation. No live ERP/Primavera/BIM integrations or verified EAC forecast are implemented. `forecast_at_completion_proxy` is actual cost plus remaining commitments only, not a true EAC forecast.

### Portfolio schedule intelligence (0.8.0)
Authenticated portfolio schedule summary aggregates PV/EV/AC only within currency buckets and derives SPI/CPI without FX conversion. Incomplete schedules remain visible but are excluded from ratios. Milestone-weighted EV is a planning proxy, not verified physical progress.

### Login throttling (0.9.0)
Five failed attempts for a normalized email/client-address key within 15 minutes trigger a 15-minute lock and HTTP 429 with `Retry-After: 900`. Correct trusted-proxy configuration and upstream rate limiting are required.

### MFA security notes (0.10.0)
TOTP uses six-digit, 30-second codes with limited clock skew and replay prevention. Recovery codes are one-time and stored as hashes. MFA failures are throttled across challenges.

### Session controls (0.11.0)
Authenticated users can list active sessions and revoke another session. Password change requires the current password and revokes other sessions.

### MFA recovery (0.12.0)
MFA reset requires the current password and an unused recovery code; changes are atomic and preserve the current session for re-enrollment.

### MFA secret encryption (0.13.0)
TOTP seeds are encrypted at rest with AES-256-GCM. Configure `CONSTRUCT_MFA_KEYRING` as a JSON object mapping key IDs to base64url-encoded 32-byte keys and `CONSTRUCT_MFA_ACTIVE_KEY_ID` as the active key ID. Keep old keys until rotation and backup retention are complete. Store keys in a managed secret store, never in source control or the database. No KMS/HSM integration is included.
