# CONSTRUCT INTELLIGENCE 0.10.0 REBUILD

## Delivered
- Optional TOTP MFA enrollment through the API and bilingual dashboard.
- MFA-enabled password logins return a short-lived challenge instead of a bearer session.
- TOTP verification supports a limited clock-skew window and prevents reuse of an accepted time step.
- Ten one-time recovery codes are issued at enrollment; only hashes are persisted.
- Failed MFA verification is throttled across challenge tokens: five failures per user in a 15-minute window.
- Added SQLite schema migrations 8, 9 and 10 for MFA credentials, challenges, recovery codes, throttles and TOTP replay tracking.

## Verification
- 78/78 automated tests pass from a cleanly extracted archive.
- Python compilation and JavaScript syntax checks pass.
- Live Uvicorn smoke checks return `/health` with version `0.10.0-rebuild`, dashboard `/` = 200 and `/app.js` = 200.
- ZIP integrity passes; the archive contains no runtime SQLite databases or Python cache artifacts.

## Important limitations
- The TOTP shared secret is stored in the prototype SQLite database without application-level encryption. Use managed encryption/key storage before production.
- Password reset delivery, account recovery workflows and self-service MFA reset are not implemented.
- SQLite remains a single-instance prototype store. Production database operations, backups, trusted-proxy configuration and independent security review remain outstanding.
