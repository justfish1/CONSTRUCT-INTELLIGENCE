# CONSTRUCT INTELLIGENCE 0.9.0 REBUILD

## Security hardening
- Persistent SQLite-backed login throttling.
- Five failed attempts for the same normalized email/client-address key within 15 minutes trigger a 15-minute lock.
- HTTP 429 responses include `Retry-After: 900`; normal credential failures remain generic HTTP 401 responses.
- Successful authentication clears the matching throttle record.
- Schema migration 7 creates the throttle table and lookup index.

## Limitations
This is a defense-in-depth application control, not a complete production rate-limiting architecture. Deployments behind proxies must configure trusted client IP handling correctly and should add edge/WAF controls. MFA, account recovery, a production migration/backup strategy, and independent security review are not included in this release.
