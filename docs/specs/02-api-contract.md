# 02 — HTTP API contract
**Proposed v1; developer publishes actual OpenAPI via drf-spectacular.** Django admin is session-authenticated at `/admin/`; no separate staff API needed. All routes have trailing slash. JSON UTF-8, IDs integer, money decimal strings (two fractional digits), timestamps ISO 8601 UTC, currency `AZN`.

| Method | Path (prefix `/api/v1`) | Auth | Success |
|---|---|---|---|
| POST | `/auth/register/` | public | 201 user |
| POST | `/auth/token/` | public | 200 access, refresh |
| POST | `/auth/token/refresh/` | refresh token | 200 access |
| GET | `/auth/me/` | JWT | 200 user |
| GET | `/categories/` | public | 200 list |
| GET | `/products/` | public | 200 paginated list |
| GET | `/products/{slug}/` | public | 200 detail |
| GET | `/cart/` | JWT | 200 cart |
| PUT | `/cart/items/{variant_id}/` | JWT | 200 cart (upsert/set absolute quantity) |
| DELETE | `/cart/items/{variant_id}/` | JWT | 204 (already absent also 204) |
| POST | `/orders/checkout/` | JWT | 201 order |
| GET | `/orders/` | JWT | 200 paginated own orders |
| GET | `/orders/{id}/` | JWT | 200 own order |
| POST | `/orders/{id}/cancel/` | JWT | 200 cancelled order (repeat no-op) |

Other routes: GET `/health/` (200 `{"status":"ok"}` when DB reachable, 503 `{"status":"unavailable"}` otherwise); GET `/api/schema/`, GET `/api/docs/`. Health unauthenticated, no diagnostic details leaked. Admin operations are Django forms/actions using shared services and permissions.

## Request and response examples
Register: `{"username":"customer1","password":"<strong-password>"}`; optional `email`. Response `{"id":1,"username":"customer1","email":""}`. Reject privilege fields and unknown write fields. Token request `{ "username": "customer1", "password": "..." }`; refresh `{ "refresh": "..." }`. API `Authorization: Bearer <access>`; admin session and CSRF remain separate. SimpleJWT proposed: 15-minute access, 1-day refresh, no rotation/blacklist in MVP; client logout clears memory tokens, not server revocation. Login rate limiting and production token revocation are follow-up needs.

Category `{"id":1,"name":"T-shirts","slug":"t-shirts"}`. Product list accepts `?category=t-shirts&page=1`, stable ordering by id, 20/page, DRF `count,next,previous,results` envelope. Categories small unpaginated array. Product detail/list item:
```json
{"id":10,"slug":"cotton-tee","name":"Cotton T-shirt","description":"Cotton","category":{"id":1,"name":"T-shirts","slug":"t-shirts"},"image_url":null,"currency":"AZN","variants":[{"id":21,"size":"M","color":"black","unit_price":"25.00","available":true}]}
```
Inactive catalog returns 404 or excluded; out-of-stock active variant shown `available:false`. Availability advisory, no reservation. Image URL absolute browser-reachable localhost URL for local MVP (or configured public origin). Product list may include variants for small MVP.

PUT cart item body `{"quantity":2}`; positive integer 1–99, reject booleans/fractions/unknown fields. Missing/inactive variant rejected 404; allow active out-of-stock cart item (checkout validates). Cart GET displays inactive/unavailable lines so customer can remove them; no stock reservation.
```json
{"items":[{"variant_id":21,"product_name":"Cotton T-shirt","size":"M","color":"black","quantity":2,"unit_price":"25.00","line_total":"50.00","available":true}],"total":"50.00","currency":"AZN"}
```
Cart `available` means active and enough stock for line quantity at read time; totals indicative current prices. PUT existing line replaces quantity, no duplicate row. DELETE may remove inactive variant line.

Checkout body only `{"recipient_name":"Example Customer","phone":"+994501234567","address":"Example delivery address"}`; trim nonempty values, length constraints per data spec; phone permits digits, spaces, +, -, parentheses and requires 7–15 digits (proposed). Never accepts prices, quantities, statuses or user IDs in body. Empty cart 409; unavailable 409; successful order:
```json
{"id":100,"status":"PENDING","recipient_name":"Example Customer","phone":"+994501234567","address":"Example delivery address","total":"50.00","currency":"AZN","created_at":"2026-12-05T08:00:00Z","items":[{"variant_id":21,"product_name":"Cotton T-shirt","size":"M","color":"black","unit_price":"25.00","quantity":2,"line_total":"50.00"}]}
```
Order list paginated newest first (created_at, id descending), same representation. Cancel body empty JSON object or no body. No other customer status update. Order ownership via scoped queryset; foreign order ID returns 404. Repeat authorized cancellation of CANCELLED returns same order without mutation.

## Error contract
Uniform app errors `{"code":"insufficient_stock","detail":"One or more items are unavailable.","fields":{}}`. `fields` optional map of field validation messages; normalize DRF/SimpleJWT validation errors via exception handler. Do not expose internal exceptions.
- 400 `validation_error`, duplicate username, invalid/unknown fields.
- 401 `not_authenticated`, `invalid_token` or `invalid_credentials`.
- 403 `permission_denied` where role forbidden; 404 `not_found` for foreign order/missing or inactive product/variant.
- 409 `empty_cart`, `insufficient_stock`, `inactive_variant`, `invalid_transition`, `invalid_cancellation`, `catalog_changed`, `total_out_of_range`.
- 500 `internal_error`; 503 health unavailable. 405/415 use framework status with normalized error if practical.

Frontend must use error code and display user-friendly detail; do not blindly retry checkout. Freeze schema before frontend integration or coordinate changes. All examples illustrative; actual IDs/timestamps and tests must come from running app.
