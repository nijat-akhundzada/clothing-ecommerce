# Critical Given–When–Then scenarios

**Status:** Test references checked against `backend/tests/` on the PR #5 branch (74 baseline tests) and the PR #6 branch (91 tests). Both suites passed in a local PostgreSQL 16 run during review. CI evidence and manual QA results are pending (Firuz and Askar).

Coverage values: **Covered** = an automated test checks the described behavior. All 13 scenarios are covered.

| ID | Given | When | Then | Automated test | Coverage |
|---|---|---|---|---|---|
| GWT-01 | One unit, two customers each have one in cart | Independent checkouts start concurrently | Exactly one success and one stock conflict; one order, stock 0, losing cart retained | `test_independent_customers_cannot_oversell` (`test_concurrency.py`) | Covered |
| GWT-02 | Cart has two variants; one unavailable | Checkout | 409; neither stock changes; no order/lines; cart intact | `test_unavailable_lines_and_late_failure_roll_back` (`test_orders.py`) | Covered |
| GWT-03 | One cart with available items | Two concurrent checkout calls for same contents | One order; other call sees empty cart; no double decrement | `test_same_cart_can_only_checkout_once` (`test_concurrency.py`) | Covered |
| GWT-04 | Pending order of two units | Two concurrent authorized cancellations | Both return cancelled representation or first success/second no-op; only two units restored total | `test_concurrent_cancellation_restores_stock_once` (`test_concurrency.py`) | Covered |
| GWT-05 | Shipped or delivered order | Cancel attempted | 409, stock and order unchanged | `test_cancellation_matrix` (`test_orders.py`) | Covered |
| GWT-06 | Customer A owns order | Customer B reads/cancels | 404; no mutation | `test_order_ownership_and_idempotent_cancellation` (`test_orders.py`) | Covered |
| GWT-07 | Order has original price/labels | Admin edits catalog | History retains original snapshots and total | `test_checkout_uses_current_price_and_keeps_snapshot` (`test_orders.py`) | Covered |
| GWT-08 | Stock 1 | Concurrent checkout of 1 and staff adjustment -1 | Only one reduction succeeds; stock 0; no lost update | `test_checkout_races_negative_staff_stock_adjustment` (`test_concurrency.py`); two adjustments also tested by `test_concurrent_stock_adjustments_use_current_quantity` | Covered |
| GWT-09 | Pending order | Staff attempts direct delivered transition | 409/service rejection; unchanged | `test_transition_matrix` (`test_orders.py`) | Covered |
| GWT-10 | Confirmed order | Customer attempts cancellation | 409; unchanged; permitted staff may cancel | `test_cancellation_matrix` (`test_orders.py`) | Covered |
| GWT-11 | Variant or product/category inactive after cart add | Checkout | 409; no order or stock mutation | `test_checkout_rejects_catalog_deactivated_after_cart_add` (`test_orders.py`), run for an inactive variant, product and category | Covered |
| GWT-12 | Pending order | Staff ships only after confirmation while cancellation races | State reflects valid serialized transitions; no shipped-and-restored state | `test_staff_shipping_races_staff_cancellation` (`test_concurrency.py`); sequential rules also in `test_transition_matrix` and `test_cancellation_matrix` | Covered |
| GWT-13 | Cart has current available item | Client submits price/total fields | Reject unexpected fields; server-derived total only | `test_checkout_rejects_client_price_and_invalid_contact` and `test_cart_validation_upsert_and_deactivation` (`test_orders.py`) | Covered |

## Additional automated checks

- Historical online orders (retired United Payment): `test_historical_order_without_approval_keeps_allocated_stock` and `test_approved_historical_order_fulfills_without_changing_payment_or_stock` (`test_legacy_payments.py`).
- Checkout is offline only: `test_checkout_is_offline_only_and_payment_routes_are_removed` (`test_legacy_payments.py`), available after PR #6.
- Rollback of a failed cancellation: `test_cancellation_rolls_back_after_partial_restoration` (`test_orders.py`).
- Only permitted staff can fulfill or cancel: `test_nonstaff_and_unpermitted_staff_cannot_fulfill` (`test_orders.py`) and `test_fulfillment_actions_cannot_bypass_permissions_or_state` (`test_admin.py`).

## Notes

Concurrency must be automated using PostgreSQL, separate DB connections and real commits, synchronized starts, finite timeout, final database assertions. Do not infer concurrency correctness from a manual double-click or SQLite. The existing concurrency tests follow this approach.
