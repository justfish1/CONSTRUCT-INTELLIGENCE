# CONSTRUCT INTELLIGENCE 0.12.0-rebuild

## Account security
- Added an authenticated MFA recovery/reset operation requiring both the current account password and an unused one-time recovery code.
- Recovery code consumption, MFA removal, challenge/throttle cleanup and revocation of other active sessions occur in one SQLite transaction.
- The current authenticated session is preserved so the account owner can immediately re-enroll MFA; other sessions are revoked.
- Added store and API coverage for authorization, wrong-password rejection, one-time recovery-code use and session revocation.

## Security boundary
- This is a recovery path based on two existing proofs, not email-based password reset. No email delivery provider is configured, so password-reset links are not claimed as implemented.
- TOTP secrets remain unencrypted in the SQLite prototype and require managed encryption/key custody before production.
- SQLite is not yet validated for multi-instance production deployment. Independent security review remains outstanding.
