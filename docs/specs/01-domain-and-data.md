# 01 — Domain model and data contract
**Proposed baseline.** Developer owns migrations. Use Django BigAutoField IDs, timezone-aware UTC timestamps, PostgreSQL constraints. Names below are logical, not mandatory SQL table prefixes.

| Entity (app) | Fields and constraints |
|---|---|
| User (identity) | Custom AbstractUser configured before first migration; unique username, optional email, hashed password, staff/active flags managed by Django. Public registration forces nonstaff. |
| Category (catalog) | id, name (100), unique slug (120), is_active, timestamps |
| Product (catalog) | id, category FK PROTECT, name (160), unique slug (180), description (text), image (optional ImageField), is_active, timestamps |
| Variant (catalog) | id, product FK PROTECT, size (16), color (32), unit_price Decimal(12,2) >= 0, is_active, timestamps; unique(product,size,color). Normalize size uppercase and color lowercase/trim; product FK immutable after creation. |
| Stock (inventory) | variant OneToOne PROTECT, quantity integer >= 0, updated_at; create with 0 when variant created, in same transaction. |
| Cart (cart) | user OneToOne CASCADE, timestamps; persistent row; get_or_create before locking, no row deletion during checkout |
| CartItem (cart) | cart FK CASCADE, variant FK PROTECT, quantity int 1–99; unique(cart,variant) |
| Order (orders) | id, user FK PROTECT, status enum, recipient_name (120), phone (32), address (500), total Decimal(16,2) >= 0, currency AZN, created_at, updated_at |
| OrderItem (orders) | order FK PROTECT, variant FK PROTECT, product_name/size/color snapshots, unit_price Decimal(12,2) >= 0, quantity int 1–99, line_total Decimal(16,2) >= 0; unique(order,variant). Immutable. |

Add DB CheckConstraint for quantities/prices/totals/status and UniqueConstraint for variant and cart/order lines. Order line total and order total derived by services, not writable in serializers/admin. Index orders by (user, created_at), (status, created_at) and catalog filter fields as useful; avoid redundant FK indexes. Validate field lengths and normalized variants; image uploads JPEG/PNG/WebP up to 5 MB (proposed), use Pillow and randomized filenames; no SVG/executable media. Protect referenced rows; prefer deactivation. Disable destructive staff actions on orders, stock, variants and products; category deletion only when unreferenced. No hard-delete API.

## Public module interfaces (illustrative names, preserve behavior)
- identity: `register_customer`, `get_customer`; Django auth/permissions.
- catalog: `list_active_products`, `get_variant`, `lock_sellable_variants(ids)` (inside caller transaction; locks products, then variants; verify category active too under category lock as below); `create_variant` coordinates stock initialization via inventory service.
- inventory: `initialize_stock`, `lock_stocks(ids)`, `allocate_locked`, `restore_locked`, `adjust_stock`.
- cart: `get_or_create_cart(user)`, `lock_cart(user)`, `set_item`, `remove_item`, `read_locked_items`, `clear_locked_cart`.
- orders: `checkout(user, recipient)`, `cancel_order(actor, order_id)`, `transition_order(actor, order_id, target)`, `list_customer_orders`.

Public interfaces live in `public.py` or exported services, not direct cross-app private mutation. Keep stock initialization wiring in catalog service with local import if needed; inventory does not call catalog mutation services. FK imports do not justify cyclical business service calls. Auth registration need not create cart; cart lazily created on first authenticated use.

## Locking and transactions
- Use default PostgreSQL READ COMMITTED and `transaction.atomic()`. No network calls inside transactions. Lock individual querysets in order, avoid accidental JOIN row locks; use `select_for_update()` with explicit ordered evaluation. Order IDs/PKs ascending within each table. All stock mutations use the same stock-row lock.
- Checkout: ensure persistent cart exists before outer transaction, lock cart, read items; collect immutable variant/product/category links; lock referenced categories ascending, products ascending, variants ascending, then stocks ascending. Re-read locked state and prices, validate active/quantity and calculate total; create order/lines, decrement stock, clear items; commit. Product category and variant product relationships are immutable after creation (chosen MVP default); staff can deactivate/recreate. Verify discovered relationships after locking; on unexpected change roll back with 409 `catalog_changed`. Catalog activation/price changes lock their own rows; multi-row admin edits use same category→product→variant order; no product/variant inlines that bypass services.
- Cart writes: same persistent cart lock, then item change; adding quantity is not a reservation. Do not acquire stock locks for cart edits. Public reads need not lock.
- Cancellation: lock order, check actor/status; for eligible order lock affected stock rows ascending, add ordered quantities, set cancelled and commit. Already cancelled is authorized no-op. Staff status changes lock order. No cancellation path ever acquires cart/catalog locks after stock.
- Admin adjustment: transaction, lock stock row, check signed delta, apply or reject; do not use stale form absolute quantity. No general `save()` or bulk `update()` for stock/status from admin. Avoid stock-to-catalog lock order reversal.
- Missing stock row is internal integrity failure; roll back and log sanitized error, never silently assume zero. Unexpected exceptions return generic 500. No automatic retries on arbitrary failure; client may inspect cart/orders before retry. Same-cart duplicate prevention does not promise permanent request-id idempotency if customer subsequently adds items.

## Migration sequencing
Identity first (AUTH_USER_MODEL), then catalog (Category/Product/Variant), inventory (Stock), cart and orders. Keep migration dependencies acyclic; use swappable user dependency. Run `makemigrations --check --dry-run` in CI. Test clean migration and demo seed. No database schema creation outside migrations.
