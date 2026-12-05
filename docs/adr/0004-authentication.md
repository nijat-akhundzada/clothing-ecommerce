# ADR-0004 — Authentication boundary
Status: Proposed baseline for team confirmation.

Context: Browser storefront uses REST, Django admin already supports staff session auth. One-day local MVP.

Decision: Custom AbstractUser, public nonstaff registration, JWT API authentication (SimpleJWT), admin session + CSRF + Django permissions. Store tokens only in client memory; refresh within page session; reload requires login. Strict local CORS origin. Logout clears client memory only.

Alternatives: localStorage/sessionStorage (persistent JS-readable credentials); HttpOnly cookies with refresh rotation and CSRF design (preferred candidate for later commercial hardening, more integration now); session-only API (cross-origin cookie configuration).

Consequences: simpler scope, reload UX tradeoff, JWT remains valid until expiry and XSS remains a risk. Real commercial release requires TLS, security review, revocation/rate limits, persistent auth decision and privacy work. Never log credentials or tokens.
