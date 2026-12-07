# 11 Commercial storefront and hosted payments

Specs 00–10 describe the academic MVP. This extension keeps its framework, JWT and staff authorization, variant-level stock, immutable snapshots, and offline order semantics. Commercial code builds on the critical scenario suite in PR #5.

## Storefront and data

The catalog keeps its existing 20-row pagination. The product list accepts category, text search, size, color, minimum/maximum price, availability, featured and sort. Variant criteria must match a single active variant. Price ordering uses the least expensive matching variant, then product ID breaks ties. Product galleries preserve the existing cover image and add ordered image records. The storefront includes collection navigation, featured and new styles, a filter drawer, wishlists and a cart drawer. Staff manage featured products and collection messaging through Unfold. Wishlist records are unique per customer and product. Product removal from public sale also removes it from visible wishlist results.

API additions include `GET /catalog/facets/`, `GET /wishlist/`, `PUT|DELETE /wishlist/{product_id}/`, `POST /cart/items/{variant_id}/` for atomic additions, and `GET /payments/options/` for payment discovery. The customer can inspect or start their payment using `GET|POST /orders/{id}/payment/` and verify it using `POST /orders/{id}/payment/verify/`. The product representation adds images and merchandising fields. Existing catalog, cart and checkout response fields remain supported.

## Hosted payments

Offline remains the default. Online checkout adds `payment_method=united_payment` and requires a customer-scoped UUID `checkout_key`. A retry with the same key and contact request returns the original order. A different contact request conflicts. Checkout creates the order, allocates stock and creates one payment intent in the same transaction. The payment intent has a unique merchant UUID, immutable amount and currency, integer provider units, optional unique provider transaction ID and separate status.

Start claims a new intent under the order lock, then contacts United Payment outside the transaction. It never resends checkout after a claim, even if the response was lost. A reconciliation request asks the detailed status endpoint by the recorded merchant ID. A missing or contradictory response stays unresolved. An unresolved payment keeps its allocated inventory. Only independently verified approved purchases can be fulfilled. Verified failure, decline or cancellation cancels the pending order and restores stock in the same transaction. A fresh, unclaimed intent can be explicitly cancelled. Paid cancellations require external refund handling and are blocked. Payment writes and manual cancellation both lock order before payment and stock. Provider calls use bounded HTTPS requests, reject redirects, and validate hosted checkout origins. Return pages are informational and ask the authenticated owner to verify. There is no unauthenticated payment-state mutation.

Provider reference is Go Payment revision `0c3523c`. Authenticate with `POST /auth/` and pass the returned token as `x-auth-token` to `POST /transactions/checkout` and `POST /transactions/transaction-status-by-order-id-detailed`. Checkout supplies `clientOrderId`, integer `amount`, `language`, and HTTPS `successUrl`, `cancelUrl`, `declineUrl`. It validates merchant identity, transaction ID and type, and the response `url`. Verification requires matching IDs, exact amount, AZN currency and purchase type, plus consistent status and success flags. Refund and reversal handling is outside this release.

## Runtime handoff

Payment is off unless `UNITED_PAYMENT_ENABLED=true`. When enabled, configure `UNITED_PAYMENT_BASE_URL`, `UNITED_PAYMENT_EMAIL`, `UNITED_PAYMENT_PASSWORD`, `UNITED_PAYMENT_AMOUNT_MULTIPLIER`, `UNITED_PAYMENT_CURRENCY=AZN`, `UNITED_PAYMENT_RETURN_ORIGIN`, `UNITED_PAYMENT_HOSTED_ORIGINS` (comma-separated), and optionally `UNITED_PAYMENT_TIMEOUT` (seconds). The Go example uses multiplier 1. Firuz must verify the merchant contract before choosing the deployment value. Fractional amounts that cannot be represented with the configured multiplier are rejected before allocation. Keep the provider credentials server-side. The public return origin must serve the Next.js payment pages over valid HTTPS. Operators can run `python manage.py reconcile_payments` and permissioned staff can verify transactions in admin.

## Acceptance

Preserve the 74 academic cases, cover catalog filters, galleries and wishlist ownership, and verify disabled and enabled checkout, provider request construction, exact amounts, idempotency, payment identity, failure restoration, duplicate attempts and concurrent state changes against PostgreSQL. Use mocked provider HTTP for automation. Live sandbox verification requires merchant credentials, merchant unit confirmation and reachable HTTPS returns. Elman updates the final architecture and requirements after review. Askar exercises desktop and mobile shopping and all sandbox return pages.

For a fresh demo run `python manage.py seed_demo --commercial-gallery`. The flag adds demo gallery photos to products without galleries and leaves existing stock intact. Customers returning from the hosted checkout can sign in again to verify using the existing in-memory authentication model.
