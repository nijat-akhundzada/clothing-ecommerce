# ADR-0004 — Authentication boundary

**Status:** Implemented. Final team review pending.

## Context

Browser storefront customers use an API on a separate local origin. Staff need Django admin permissions and CSRF protection.

## Decision

Public signup creates nonstaff accounts. Protected storefront endpoints use SimpleJWT bearer tokens and enforce customer ownership on cart, wishlist and orders. Staff use Django sessions and CSRF-protected Unfold forms. Stock and order writes are checked server-side. Fulfillment requires an active staff account with `orders.fulfill_order`. CORS uses explicitly configured frontend origins.

The storefront keeps access and refresh tokens in memory. It refreshes an expired access token within the active session and retries the affected request. A reload clears the in-memory login. Signing out clears client state.

## Alternatives

Web Storage would keep JS-readable tokens across reloads. An HttpOnly cookie design would require a cross-origin cookie and CSRF strategy. A shared session-only API would similarly couple the storefront to those browser cookie rules.

## Consequences

The selected approach avoids persistent browser token storage and makes reloads require sign-in. A copied token can remain usable until expiry. Staff sessions and the customer API have separate authentication and authorization paths. Provider callbacks and payment tokens are outside the offline-only application.
