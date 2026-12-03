# Nasah Trades Security Documentation

This document outlines security practices, configurations, and compliance considerations.

---

## Authentication & Session Security

### Password Requirements
- Minimum length: 10 characters (configurable via `PASSWORD_MIN_LENGTH`)
- Checked against common password list
- Hashed using Argon2id with:
  - Time cost: 2 iterations
  - Memory cost: 100 MB
  - Parallelism: 8 threads
- Constant-time comparison for verification

### Token Management
- Access tokens: 15 minutes TTL, HS256-signed JWT
- Refresh tokens: 30 days TTL, rotate on use, stored hashed
- Family-based revocation for logout (revokes all sessions from a device/browser)
- Token reuse detection: invalidates entire family if revoked token is used

### Login Security
- Generic error messages (no user enumeration)
- Rate limiting: 10 requests/minute per IP on auth endpoints
- Email verification required before alerts/receive signals

### CSRF Protection
- Double-submit cookie pattern
- `X-CSRF-Token` header required for state-changing requests
- SameSite=Lax on cookies

---

## API Security

### Authorization
- Every endpoint checks user authorization
- Users can only access their own data (IDOR protection)
- Admin endpoints protected by role check

### Input Validation
- All inputs validated with Pydantic
- No raw SQL queries (SQLAlchemy ORM only)
- Request size limits enforced

### Rate Limiting
- Global: 100 requests/minute
- Auth: 10 requests/minute
- Chat: 20 requests/minute
- Redis-backed sliding window counter

### Security Headers
Applied to all API responses:
- `X-Frame-Options: DENY`
- `X-Content-Type-Options: nosniff`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy: geolocation=(), microphone=(), camera=()`
- `X-Request-ID` for tracing

### OpenAPI Docs
- Only available in development mode (`DEBUG=true`)
- Disabled in production for security

---

## Database Security

### Connection
- TLS required in production
- Least-privilege database user (non-root, limited permissions)
- Connection pooling with limits

### Schema
- UUID primary keys (no auto-increment)
- Row-level security not currently applied (can be added)
- Audit logs for security-relevant events

### Backups
- PostgreSQL base backups recommended
- Point-in-time recovery enabled

---

## Infrastructure Security

### Secrets Management
- All secrets via environment variables
- No secrets in code or Docker images
- `.env` files never committed to git
- Docker images built as non-root user

### Network
- Database and Redis only accessible from backend containers
- Public API only on port 8000 (HTTP, behind TLS termination)
- Frontend only on port 3000

### TLS
- HTTPS enforced in production
- HSTS header enabled
- TLS 1.2+ required

---

## Data Protection

### Personal Data
- Email addresses stored with citext (case-insensitive)
- Password hashes never stored in plain text
- Token hashes stored for refresh tokens
- Audit logs track all privileged actions

### Encryption at Rest
- Managed PostgreSQL with encryption-at-rest recommended
- Redis persistence to disk (consider RDB/AOF encryption)

### Data Retention
- Refresh tokens: 30 days
- Email tokens: 30 minutes to 1 hour
- Audit logs: 90 days
- Chat messages: configurable retention

### Account Deletion
- User-initiated deletion via `DELETE /auth/me`
- Immediate data purge (personal data only, retained for audit)

---

## Compliance Considerations

### Financial Disclaimers
- All signals explicitly labeled as "analysis, not financial advice"
- No guarantees of profit or accuracy
- Risk of loss clearly communicated
- Backtests include standard crypto market caveats

### GDPR / Privacy
- Data minimization: only collect necessary data
- Right to access, rectify, delete
- Cookie notice required if analytics added
- Privacy policy template in `/docs/PRIVACY.md`

---

## Security Testing

### Automated Scans
- `pip-audit` for Python dependencies
- `npm audit` for frontend dependencies
- `gitleaks` for secret detection
- Static analysis: bandit, semgrep, CodeQL

### CI Integration
All security scans run in GitHub Actions:
- Dependency scanning
- Secret scanning
- Static analysis
- Security header tests

---

## Incident Response

### Detection
- Structured JSON logs with request IDs
- Sentry integration via `SENTRY_DSN` (optional)
- Audit log monitoring for suspicious patterns

### Response
1. Identify affected users/tokens
2. Rotate SECRET_KEY if compromised
3. Revoke affected token families
4. Notify users if data breach possible

---

## Security Checklist

- [x] All secrets via environment variables
- [x] Password hashing with Argon2id
- [x] JWT with short-lived access tokens
- [x] Refresh token rotation
- [x] CSRF protection for cookies
- [x] Rate limiting on sensitive endpoints
- [x] Security headers on all responses
- [x] CORS allowlist (no wildcards)
- [x] No secrets in Docker images
- [x] Input validation on all endpoints
- [x] IDOR protection on all resources
- [x] Audit logging for security events
- [x] OpenAPI docs disabled in production