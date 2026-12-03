# Nasah Trades API Documentation

This document provides notes on the API. The authoritative OpenAPI schema is generated at runtime from the FastAPI app.

---

## Authentication Flow

### 1. Register
```
POST /api/v1/auth/register
{
  "email": "user@example.com",
  "password": "secure_password_123"
}
```
Returns: 201 Created, sets access token cookie.

### 2. Verify Email
```
POST /api/v1/auth/verify-email
{
  "token": "<verification_token>"
}
```

### 3. Login
```
POST /api/v1/auth/login
{
  "email": "user@example.com",
  "password": "secure_password_123"
}
```
Returns: 200 OK, sets access/refresh token cookies.

### 4. Refresh Token
```
POST /api/v1/auth/refresh
Cookie: refresh_token=<token>
```
Returns: New access token cookie.

### 5. Logout
```
POST /api/v1/auth/logout
```
Revokes token family, clears cookies.

---

## Rate Limiting

- **Default:** 100 requests/minute
- **Auth endpoints:** 10 requests/minute
- **Chat endpoints:** 20 requests/minute

Rate limit headers returned:
- `X-RateLimit-Limit`
- `X-RateLimit-Remaining`
- `X-RateLimit-Reset`

---

## Error Responses

All errors follow this format:
```json
{
  "error": {
    "code": "string",
    "message": "string",
    "details": {},
    "request_id": "uuid"
  }
}
```

Common error codes:
- `validation_error` - Invalid request data
- `authentication_error` - Invalid/expired credentials
- `authorization_error` - Insufficient permissions
- `not_found` - Resource doesn't exist
- `conflict` - Resource already exists
- `rate_limit_exceeded` - Too many requests
- `data_staleness` - Market data unavailable

---

## Request IDs

Every request gets a unique `X-Request-ID` header. Include this with any support requests for easier debugging.

---

## CORS

Allowed origins are configured via `ALLOWED_ORIGINS` environment variable. In production, only specific origins are allowed (no wildcards).