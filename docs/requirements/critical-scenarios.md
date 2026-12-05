# Critical Given–When–Then scenarios
**Draft — automated tests owned by developer, reviewed by team; manual execution by Askar.**

| ID | Given | When | Then |
|---|---|---|---|
| GWT-01 | One unit, two customers each have one in cart | Independent checkouts start concurrently | Exactly one success and one stock conflict; one order, stock 0, losing cart retained |
| GWT-02 | Cart has two variants; one unavailable | Checkout | 409; neither stock changes; no order/lines; cart intact |
| GWT-03 | One cart with available items | Two concurrent checkout calls for same contents | One order; other call sees empty cart; no double decrement |
| GWT-04 | Pending order of two units | Two concurrent authorized cancellations | Both return cancelled representation or first success/second no-op; only two units restored total |
| GWT-05 | Shipped or delivered order | Cancel attempted | 409, stock and order unchanged |
| GWT-06 | Customer A owns order | Customer B reads/cancels | 404; no mutation |
| GWT-07 | Order has original price/labels | Admin edits catalog | History retains original snapshots and total |
| GWT-08 | Stock 1 | Concurrent checkout of 1 and staff adjustment -1 | Only one reduction succeeds; stock 0; no lost update |
| GWT-09 | Pending order | Staff attempts direct delivered transition | 409/service rejection; unchanged |
| GWT-10 | Confirmed order | Customer attempts cancellation | 409; unchanged; permitted staff may cancel |
| GWT-11 | Variant or product/category inactive after cart add | Checkout | 409; no order or stock mutation |
| GWT-12 | Pending order | Staff ships only after confirmation while cancellation races | State reflects valid serialized transitions; no shipped-and-restored state |
| GWT-13 | Cart has current available item | Client submits price/total fields | Reject unexpected fields; server-derived total only |

Concurrency must be automated using PostgreSQL, separate DB connections and real commits, synchronized starts, finite timeout, final database assertions. Do not infer concurrency correctness from a manual double-click or SQLite. Record actual results later.
