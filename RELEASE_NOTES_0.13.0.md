# CONSTRUCT INTELLIGENCE 0.13.0-rebuild

## Security improvements
- AES-256-GCM encryption at rest for MFA TOTP seeds.
- Key-ID-tagged encrypted secret envelopes.
- Environment-configured keyring and active encryption key.
- Explicit re-encryption operation for key rotation.
- Legacy plaintext MFA seeds are upgraded after successful read when a valid keyring is configured.

## Configuration
Set `CONSTRUCT_MFA_KEYRING` to a JSON object of key IDs and base64url-encoded 32-byte keys, and `CONSTRUCT_MFA_ACTIVE_KEY_ID` to the active ID. Keep old keys available until rotation and backup retention are complete. Store keys in a managed secret store, not in the database or source repository.

## Verification
Test suite includes encryption-at-rest, wrong-key rejection, and key rotation coverage. A configured keyring is mandatory for MFA enrollment or reading legacy plaintext MFA secrets.

## Remaining limitations
No KMS/HSM integration is included. Production key provisioning, access controls, rotation scheduling, backup/restore drills, and independent security review remain operational requirements.
