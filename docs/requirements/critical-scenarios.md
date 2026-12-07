# Critical Given–When–Then scenarios

**Status:** Test references checked against `backend/tests/` on `main` after PR #2. The full automated suite (69 tests) passed in a local PostgreSQL 16 run during review. CI evidence and manual QA results are pending (Firuz and Askar).

Coverage values: **Covered** = an automated test checks the described behavior. **Partial** = a test checks part of it. **Not covered** = no automated test found.

| ID | Given | When | Then | Automated test | Coverage |
|---|---|---|---|---|---|
| GWT-01 | One unit, two customers each have one in cart | Independent checkouts start concurrently | Exactly one success and one stock conflict; one order, stock 0, losing cart retained | `test_independent_customers_cannot_oversell` (`test_concurrency.py`) | Covered |
| GWT-02 | Cart has two variants; one unavailable | Checkout | 409; neither stock changes; no order/lines; cart intact | `test_unavailable_lines_and_late_failure_roll_back` (`test_orders.py`) | Covered |
| GWT-03 | One cart with available items | Two concurrent checkout calls for same contents | One order; other call sees empty cart; no double decrement | `test_same_cart_can_only_checkout_once` (`test_concurrency.py`) | Covered |
| GWT-04 | Pending order of two units | Two concurrent authorized cancellations | Both return cancelled representation or first success/second no-op; only two units restored total | `test_concurrent_cancellation_restores_stock_once` (`test_concurrency.py`) | Covered |
| GWT-05 | Shipped or delivered order | Cancel attempted | 409, stock and order unchanged | `test_cancellation_matrix` (`test_orders.py`) | Covered |
| GWT-06 | Customer A owns order | Customer B reads/cancels | 404; no mutation | `test_order_ownership_and_idempotent_cancellation` (`test_orders.py`) | Covered |
| GWT-07 | Order has original price/labels | Admin edits catalog | History retains original snapshots and total | `test_checkout_uses_current_price_and_keeps_snapshot` (`test_orders.py`) | Covered |
| GWT-08 | Stock 1 | Concurrent checkout of 1 and staff adjustment -1 | Only one reduction succeeds; stock 0; no lost update | `test_concurrent_stock_adjustments_use_current_quantity` (`test_concurrency.py`) races two stock adjustments, not a checkout against an adjustment | Partial |
| GWT-09 | Pending order | Staff attempts direct delivered transition | 409/service rejection; unchanged | `test_transition_matrix` (`test_orders.py`) | Covered |
| GWT-10 | Confirmed order | Customer attempts cancellation | 409; unchanged; permitted staff may cancel | `test_cancellation_matrix` (`test_orders.py`) | Covered |
| GWT-11 | Variant or product/category inactive after cart add | Checkout | 409; no order or stock mutation | `test_cart_validation_upsert_and_deactivation` (`test_orders.py`) checks an inactive variant at checkout; `test_catalog_filters_and_availability` (`test_catalog.py`) checks product and category availability in the catalog only | Partial |
| GWT-12 | Pending order | Staff ships only after confirmation while cancellation races | State reflects valid serialized transitions; no shipped-and-restored state | Sequential rules are covered by `test_transition_matrix` and `test_cancellation_matrix`; no concurrent ship-versus-cancel test | Partial |
| GWT-13 | Cart has current available item | Client submits price/total fields | Reject unexpected fields; server-derived total only | `test_checkout_rejects_client_price_and_invalid_contact` and `test_cart_validation_upsert_and_deactivation` (`test_orders.py`) | Covered |

## Additional automated checks

- Rollback of a failed cancellation: `test_cancellation_rolls_back_after_partial_restoration` (`test_orders.py`).
- Only permitted staff can fulfill or cancel: `test_nonstaff_and_unpermitted_staff_cannot_fulfill` (`test_orders.py`) and `test_fulfillment_actions_cannot_bypass_permissions_or_state` (`test_admin.py`).

## Gaps to report to the developer

1. GWT-08: no test races a checkout against a staff stock adjustment.
2. GWT-11: checkout is not tested with an inactive product or category, only with an inactive variant.
3. GWT-12: no concurrent test of shipping against cancellation.

## Notes

Concurrency must be automated using PostgreSQL, separate DB connections and real commits, synchronized starts, finite timeout, final database assertions. Do not infer concurrency correctness from a manual double-click or SQLite. The existing concurrency tests follow this approach.
