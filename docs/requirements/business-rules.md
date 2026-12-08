# Business rules
**Final offline-only scope** — baseline specs 01–02 and extension spec 11.

| Rule | Required behavior |
|---|---|
| BR-01 | Only active category, product and variant are sellable; public reads hide inactive entries. |
| BR-02 | Variant is unique per product/size/color; normalized size/color strings; price Decimal >= 0, stock integer >= 0. |
| BR-03 | One cart/customer, one line/variant; integer quantity 1–99. Cart addition does not reserve stock and may exceed current availability; checkout revalidates. |
| BR-04 | Checkout accepts recipient/phone/address only, never client price or total. Current variant prices and labels are snapped in order lines. |
| BR-05 | Order, lines, inventory decrement and cart clear commit together or roll back together. Concurrent checkouts serialize on cart and stock rows. |
| BR-06 | Only legal forward status changes and cancellation permitted. For offline orders, owner may cancel pending; staff with fulfillment permission pending/confirmed. Terminal states cannot change. |
| BR-07 | Cancellation restores ordered quantities exactly once, under order and stock locks in one transaction. Authorized repeat of already cancelled order is a no-op. |
| BR-08 | Staff stock adjustments are signed integer deltas with row locks and nonnegative result. No direct stock editing. |
| BR-09 | Customer accesses only own cart/orders; staff uses Django permissions; public registration cannot create staff. |
| BR-10 | Historical order lines and totals immutable; referenced products/variants protected; deactivate rather than delete. |
| BR-11 | Price and totals in AZN, Decimal(12,2) unit price and Decimal(16,2) totals, no shipping/tax/discount calculation; reject totals exceeding storage capacity. |
| BR-12 | New checkout is offline only. No active gateway, carrier or refund integration. Order status describes fulfillment; historical payment status is read-only. |

Status transition table (offline orders):
| From | Allowed to | Actor |
|---|---|---|
| PENDING | CONFIRMED | staff with fulfillment permission |
| PENDING | CANCELLED | owner or permitted staff |
| CONFIRMED | SHIPPED, CANCELLED | permitted staff |
| SHIPPED | DELIVERED | permitted staff |
| DELIVERED | none | none |
| CANCELLED | none (repeat cancellation returns unchanged) | owner or permitted staff who may access order |

All other transitions reject without changes. For owner repeat on a staff-cancelled order, return unchanged cancelled order, never restore again. API errors as defined in spec 02.

Historical online orders: existing cancelled orders remain unchanged; other legacy orders cannot be cancelled through normal order actions. Fulfillment requires recorded payment approval. Unresolved allocations remain reserved. Wishlist entries are unique per user/product and inactive products are hidden. Cart POST increments quantity while PUT sets quantity, subject to the same 1–99 limit.
