# 07 — Django Unfold administration
**Owner:** Developer | **Depends on:** 04–06 | **Branch:** feat/admin-panel

Use Unfold built-in ModelAdmin integration; no Next.js admin app. Configure clear navigation: Catalog (categories, products, variants), Inventory (stock), Orders (orders, read-only lines), Customers (users with appropriate permissions). Add meaningful list display, search and status/category filters, pagination and labels. No time-consuming bespoke dashboard; simple optional counts only if critical work done.

- Staff login uses sessions and CSRF; superuser created manually. Permission-gated actions/forms; normal staff cannot manage privileges without explicit Django permissions. Customer role cannot enter admin.
- Catalog create/update follows services/locking contract; variant creation initializes stock. Make parent relationships read-only after creation. Disable unsafe bulk delete and immutable historical changes; deactivate product/variant instead.
- Stock quantity read-only; a custom adjustment form/action takes signed delta and calls inventory service inside transaction. Reject negative result. No bulk quantity edit.
- Orders and order lines view-only for fields; status changes and cancellation through explicit actions calling services with per-order permission/state checks. Disable deletion and arbitrary status edits. Prefer single-order transition actions or report per-order outcomes if bulk.

Acceptance: staff can complete demo catalog, adjustment and fulfillment flow without bypassing constraints. Nonstaff blocked, unauthorized staff blocked, invalid transitions and repeated cancellation safe. Test service wiring and admin POST paths. Verify images and static assets in Compose. Dashboard analytics remain optional.
