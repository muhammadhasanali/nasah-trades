# Nasah Trades — Architecture Decisions

This file documents key architectural decisions and their rationale.

---

## M1 Foundations Decisions

### 1. Repository Structure (Monorepo)

**Decision:** Use a monorepo structure with `backend/` and `frontend/` directories.

**Rationale:**
- Shared `.env.example`, CI configuration, and documentation at the root
- Easier to manage cross-cutting concerns (security, monitoring)
- Docker Compose can orchestrate both components seamlessly
- Aligns with the spec's repository structure

### 2. Database Technology (PostgreSQL 16)

**Decision:** Use PostgreSQL 16 with SQLAlchemy 2.0 async.

**Rationale:**
- Native UUID support with `pgcrypto` extension
- JSONB columns for flexible storage (score_breakdown, news tags, user settings)
- Excellent support for financial/time-series data
- Async support aligns with FastAPI async architecture

**Ambiguity Resolution:** Using `uuid-ossp` extension is not needed since we're using `pgcrypto` which is built-in to PostgreSQL 16.

### 3. Redis as Cache + Broker

**Decision:** Use Redis 7 for both caching and Celery broker.

**Rationale:**
- Single Redis instance reduces operational complexity
- Redis is lightweight and fast for the expected workload
- Redis Streams could be used for message durability if needed

### 4. Rate Limiting Strategy

**Decision:** Use sliding window counter via Redis.

**Rationale:**
- Simple implementation that handles bursts reasonably
- Can be enhanced to token bucket if needed for smoother rate limiting
- Window sizes configurable via environment

### 5. Error Response Format

**Decision:** Standardized error format `{ "error": { "code", "message", "details", "request_id" } }`.

**Rationale:**
- Consistent API responses aid debugging
- `request_id` enables request tracing across logs
- `code` allows programmatic error handling

### 6. Password Hashing (Argon2id)

**Decision:** Use Argon2id for password hashing.

**Rationale:**
- Winner of PHC (Password Hashing Competition)
- Memory-hard function provides protection against GPU/ASIC attacks
- Recommended by OWASP

### 7. JWT Token Strategy

**Decision:** Short-lived access tokens (15 min) + rotating refresh tokens (30 days).

**Rationale:**
- Limits exposure if access token is compromised
- Refresh token rotation prevents replay attacks
- Family-based revocation allows logout of all sessions

### 8. Configuration Validation

**Decision:** Use Pydantic Settings with strict validation.

**Rationale:**
- Fail-fast on startup if configuration is wrong
- Type-safe environment variable parsing
- Field-level validation for complex constraints

---

## Security Decisions

### 9. CSRF Protection

**Decision:** Double-submit cookie pattern for cookie-based auth.

**Rationale:**
- Simpler than SameSite + CSRF token
- Works well with our dual-mode auth (cookies + Bearer)
- Header-based protection for state-changing requests

### 10. Input Sanitization for News

**Decision:** Sanitize all untrusted input (news headlines) before LLM processing.

**Rationale:**
- Prompt injection is a real threat
- Use clearly delimited "untrusted data" blocks
- LLM responses are validated against tool output

---

## Frontend Decisions

### 11. Charting Library

**Decision:** Use TradingView's lightweight-charts for price charts.

**Rationale:**
- Open-source, no licensing fees
- Excellent performance for real-time data
- Good TypeScript support
- Familiar appearance for traders

### 12. API Client Generation

**Decision:** Generate frontend types from OpenAPI schema using `openapi-typescript`.

**Rationale:**
- Ensures type safety between frontend and backend
- No manual type synchronization needed
- Changes in API automatically surface in frontend

---

## Open Questions

1. **LLM Guardrails:** Should we implement a secondary LLM call to verify tool outputs contain expected prices/levels, or just schema validation?
2. **On-chain Data:** If `ONCHAIN_PROVIDER=none`, should we use a mock/mock data for development, or skip entirely?
3. **Email Verification:** Should we support magic link auth in addition to password reset?

---

## Future Considerations

- **Pluggable Strategies:** The Strategy base class allows adding new strategies without modifying core engine
- **Multiple Exchanges:** ccxt abstraction makes adding new exchanges straightforward
- **Internationalization:** next-intl setup ready for additional languages