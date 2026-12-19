# CONSTRUCT INTELLIGENCE 0.11.0-rebuild

## Included
- Opaque session IDs with schema migration 11 and legacy-session backfill.
- Authenticated listing of active sessions.
- User-scoped revocation of a selected other session; the current session is protected from accidental revocation.
- Password change requiring the current password; all other sessions are revoked after a successful change.
- API and operational-store regression coverage.

## Security boundaries
- Email-based password reset is not included because a verified mail delivery provider/configuration is not available.
- Password change preserves the caller's session; users should explicitly log out after changing credentials on an untrusted device.
- This rebuild has not undergone an independent security audit and is not certified production-ready.
