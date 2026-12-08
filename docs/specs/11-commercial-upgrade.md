# 11 Commercial storefront

Specs 00–10 describe the academic MVP. This extension preserves its framework, JWT and staff authorization, variant-level stock, immutable snapshots, and offline order lifecycle. It builds on the critical scenario suite in PR #5.

## Storefront and data

The catalog keeps its 20-row pagination. Customers can filter by category, text search, size, color, minimum and maximum price, availability, and featured status. Variant criteria must match a single active variant. Price ordering uses the least expensive matching variant, then product ID breaks ties. The storefront appends results on Load More and restores the listing state when customers return from a product detail page.

Product galleries preserve the existing cover image and add ordered image records. The storefront includes collection navigation, featured and new styles, mobile filters, wishlists, and a cart drawer. Staff manage featured products and collection messaging through Unfold. Wishlist records are unique per customer and product. Products removed from public sale are hidden from wishlist results.

API additions include `GET /catalog/facets/`, `GET /wishlist/`, `PUT|DELETE /wishlist/{product_id}/`, and `POST /cart/items/{variant_id}/` for atomic additions. Product responses include images and merchandising fields.

## Offline checkout

Checkout accepts the recipient name, phone, and address described in the academic API contract. Payment is arranged offline. Checkout allocates stock and clears the cart in the same transaction. Authorized staff move orders through `PENDING → CONFIRMED → SHIPPED → DELIVERED`. The original cancellation rules and atomic stock restoration apply to offline orders.

## Historical online orders

The former United Payment implementation and its provider tests are preserved on `archive/united-payment-integration`. The application retains the applied migrations and historical database rows. Checkout creates offline orders only. Existing order responses retain a read-only payment method and status for historical orders. Authorized staff can inspect the legacy payment record in Unfold.

A historical online order can progress through staff fulfillment only if it has a recorded approval. Cancellation of an active legacy online order through FORMA is blocked. Existing cancelled orders remain cancelled. Unverified or missing payment records require staff review, and their allocated inventory stays in place. This release performs no reconciliation or stock adjustments on historical orders.

## Verification and deployment

Run the academic and commercial suites against PostgreSQL. Verify fresh migrations and upgrades from the archived schema using historical payment fixtures. Manual QA should cover product browsing, wishlist, checkout, and staff fulfillment.

For development, run `python manage.py seed_demo --expanded --commercial-gallery` to load the 24-style demo catalog with galleries. Re-running the command preserves existing inventory and orders.

Deploy the backend and storefront together because older storefront builds still send payment selection fields to checkout. Preserve the database and take normal deployment backups. The deployed application no longer needs provider credentials, payment callbacks, or reconciliation jobs. Remove obsolete provider settings and schedules from the deployment environment.
