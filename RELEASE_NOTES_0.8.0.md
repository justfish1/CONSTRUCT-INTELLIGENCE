# CONSTRUCT INTELLIGENCE 0.8.0 — Rebuild Release

## Included
- Authenticated organization portfolio schedule analytics, with analysis date selection.
- Currency-isolated PV/EV/AC aggregation and derived SPI/CPI.
- Separate visibility for complete, incomplete and unconfigured project schedules.
- Arabic/English dashboard schedule health panel.
- Revoke-other-sessions security endpoint.

## Verification
- 69 automated tests pass from a clean extracted archive.
- Python compileall passes.
- Node JavaScript syntax check passes.
- Live Uvicorn smoke checks: `/health` = 200; `/` = 200; `/app.js` = 200; protected schedule endpoint without authentication = 401.

## Important limitations
- Schedule EV remains a weighted-budget proxy, not verified physical progress.
- No independent security audit, MFA, password recovery, distributed rate limiting, production migration framework, or production database deployment validation.
- No live ERP, Primavera or BIM integration.
